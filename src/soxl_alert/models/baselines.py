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
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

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


def make_models(chart_columns: list[str], C: float = 1.0) -> list[Baseline]:
    return [
        NaivePrevalence(),
        ChartRule(),
        VolRule(),
        LogReg(name="logreg_chart", columns=tuple(chart_columns), C=C),
        LogReg(name="logreg_all", C=C),
    ]
