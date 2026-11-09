"""Phase 3 baseline models (plan section 6, steps 1-3 of the model ladder).

Every model maps a feature frame to P(event) and is fitted on training rows only: anything learned
from data (base rates, state rates, tercile cut points, imputation medians, scaling, coefficients)
comes from the training fold. Hyperparameters are fixed in advance; nothing is tuned here.

- ``naive``: the training base rate for every row.
- ``rule_chart``: chart state at t, defined a priori -- ``overbought`` (RSI > 70 or close above
  E_상한), ``oversold`` (RSI < 30 or close below E_하한), else ``neutral`` -- and P(event) is the
  training event rate in that state (Laplace smoothed toward the base rate).
- ``rule_vol``: realized-volatility tercile (rv_20), cut points from the training rows.
- ``logreg_chart`` / ``logreg_all``: L2 logistic regression (C = 1.0) on the chart-indicator
  features / all features, after median imputation and standardization fitted on training rows.
- ``random_forest`` / ``lightgbm`` / ``xgboost``: tree ensembles on all features (missing values
  handled natively), with conservative hyperparameters fixed in advance in config
  (``baselines.tree_params``) -- shallow trees, large leaves, subsampling -- because the
  development set is small (about 3,300 overlapping rows). Seeds and thread counts are fixed so
  that results are reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from soxl_alert.live.guard import refuse_training

CHART_GROUPS = ("rsi", "stochastic", "bands")


class Baseline:
    name: str = "baseline"
    constant: bool = False

    def fit(self, X: pd.DataFrame, y: pd.Series) -> Baseline:  # pragma: no cover - interface
        raise NotImplementedError

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError


@dataclass
class NaivePrevalence(Baseline):
    name: str = "naive"
    constant: bool = True
    rate_: float = field(default=np.nan, init=False)

    def fit(self, X, y):
        refuse_training("model fit", X)
        self.rate_ = float(np.mean(y))
        return self

    def predict_proba(self, X):
        return np.full(len(X), self.rate_)


def chart_state(X: pd.DataFrame) -> pd.Series:
    over = (X["rsi"] > 70) | (X["dist_e_upper"] > 0)
    under = (X["rsi"] < 30) | (X["dist_e_lower"] < 0)
    state = np.select([over & ~under, under & ~over], ["overbought", "oversold"], "neutral")
    return pd.Series(state, index=X.index)


@dataclass
class StateRateModel(Baseline):
    """P(event | state) from training counts, smoothed: (events + m*base) / (n + m)."""

    name: str = "rule"
    smoothing: float = 10.0
    rates_: dict = field(default_factory=dict, init=False)
    base_: float = field(default=np.nan, init=False)

    def states(self, X: pd.DataFrame, fitting: bool) -> pd.Series:  # pragma: no cover
        raise NotImplementedError

    def fit(self, X, y):
        refuse_training("model fit", X)
        y = pd.Series(np.asarray(y, dtype=float), index=X.index)
        s = self.states(X, fitting=True)
        self.base_ = float(y.mean())
        g = y.groupby(s)
        m = self.smoothing
        self.rates_ = {
            k: float((g.sum()[k] + m * self.base_) / (g.count()[k] + m)) for k in g.count().index
        }
        return self

    def predict_proba(self, X):
        s = self.states(X, fitting=False)
        return s.map(self.rates_).fillna(self.base_).to_numpy(dtype=float)


@dataclass
class ChartRule(StateRateModel):
    name: str = "rule_chart"

    def states(self, X, fitting):
        return chart_state(X)


@dataclass
class VolRule(StateRateModel):
    name: str = "rule_vol"
    cuts_: tuple = field(default=(), init=False)

    def states(self, X, fitting):
        rv = X["rv_20"]
        if fitting:
            self.cuts_ = tuple(np.nanquantile(rv, [1 / 3, 2 / 3]))
        lo, hi = self.cuts_
        return pd.Series(np.select([rv <= lo, rv <= hi], ["low", "mid"], "high"), index=X.index)


@dataclass
class LogReg(Baseline):
    name: str = "logreg_all"
    columns: tuple[str, ...] = ()
    C: float = 1.0
    model_: object = field(default=None, init=False)
    used_: tuple[str, ...] = field(default=(), init=False)

    def fit(self, X, y):
        refuse_training("model fit", X)
        cols = [c for c in (self.columns or X.columns) if X[c].notna().any()]
        self.used_ = tuple(cols)
        self.model_ = make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            LogisticRegression(C=self.C, l1_ratio=0.0, solver="lbfgs", max_iter=5000),
        )
        self.model_.fit(X[list(cols)], np.asarray(y, dtype=int))
        return self

    def predict_proba(self, X):
        return self.model_.predict_proba(X[list(self.used_)])[:, 1]

    def coefficients(self) -> pd.Series:
        """Standardized coefficients (per 1 training-std change of the feature)."""
        return pd.Series(self.model_[-1].coef_[0], index=list(self.used_))


@dataclass
class TreeModel(Baseline):
    """A tree ensemble built by ``factory()``; fitted on training rows only."""

    name: str = "tree"
    params: dict = field(default_factory=dict)
    kind: str = ""  # random_forest | lightgbm | xgboost (defaults to ``name``)
    columns: tuple[str, ...] = ()  # feature subset; empty = all
    model_: object = field(default=None, init=False)
    columns_: tuple[str, ...] = field(default=(), init=False)

    def _build(self):
        p = dict(self.params)
        kind = self.kind or self.name
        if kind == "random_forest":
            from sklearn.ensemble import RandomForestClassifier

            return RandomForestClassifier(**p)
        if kind == "lightgbm":
            from lightgbm import LGBMClassifier

            return LGBMClassifier(**p)
        if kind == "xgboost":
            from xgboost import XGBClassifier

            return XGBClassifier(**p)
        raise ValueError(f"unknown tree model {kind}")

    def fit(self, X, y):
        refuse_training("model fit", X)
        cols = self.columns or tuple(X.columns)
        self.columns_ = tuple(c for c in cols if X[c].notna().any())
        self.model_ = self._build()
        self.model_.fit(X[list(self.columns_)], np.asarray(y, dtype=int))
        if (self.kind or self.name) == "random_forest":
            # Parallel prediction sums tree probabilities in thread order, which changes the last
            # bits between runs. Fitting is seeded; predict single-threaded for exact repeats.
            self.model_.set_params(n_jobs=1)
        return self

    def predict_proba(self, X):
        return self.model_.predict_proba(X[list(self.columns_)])[:, 1]

    def importances(self) -> pd.Series:
        """Normalized feature importances (impurity for RF, gain for LightGBM/XGBoost)."""
        imp = np.asarray(self.model_.feature_importances_, dtype=float)
        total = imp.sum()
        return pd.Series(imp / total if total > 0 else imp, index=list(self.columns_))


DEFAULT_TREE_PARAMS = {
    "random_forest": {
        "n_estimators": 500,
        "min_samples_leaf": 20,
        "max_features": "sqrt",
        "random_state": 0,
        "n_jobs": 4,
    },
    "lightgbm": {
        "n_estimators": 300,
        "learning_rate": 0.03,
        "num_leaves": 15,
        "min_child_samples": 50,
        "subsample": 0.8,
        "subsample_freq": 1,
        "colsample_bytree": 0.8,
        "reg_lambda": 1.0,
        "random_state": 0,
        "deterministic": True,
        "force_col_wise": True,
        "num_threads": 4,
        "verbose": -1,
    },
    "xgboost": {
        "n_estimators": 300,
        "learning_rate": 0.03,
        "max_depth": 3,
        "min_child_weight": 5,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "reg_lambda": 1.0,
        "tree_method": "hist",
        "random_state": 0,
        "n_jobs": 4,
    },
}


def make_models(
    chart_columns: list[str], C: float = 1.0, tree_params: dict | None = None
) -> list[Baseline]:
    tp = {**DEFAULT_TREE_PARAMS, **(tree_params or {})}
    if "lightgbm" in tp:
        tp["lightgbm"] = {**tp["lightgbm"], "importance_type": "gain"}
    if "xgboost" in tp:
        tp["xgboost"] = {**tp["xgboost"], "importance_type": "gain"}
    return [
        NaivePrevalence(),
        ChartRule(),
        VolRule(),
        LogReg(name="logreg_chart", columns=tuple(chart_columns), C=C),
        LogReg(name="logreg_all", C=C),
        *[TreeModel(name=n, params=p) for n, p in tp.items()],
    ]
