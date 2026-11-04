"""Phase 3: chronological (walk-forward) evaluation of the baseline models.

Everything happens inside the development period (``Dataset.dev_mask``); the final OOS period is
never read. For every scenario x horizon x direction:

1. rows = development rows whose label is known;
2. one fold per test year (``walk_forward_years``), training on all earlier rows, purged;
3. every model is refitted per fold on the training rows only; its alert threshold is set from its
   own training predictions (rate-matched: alert as often as events occurred in training);
4. out-of-fold predictions from all test years are pooled and scored.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from soxl_alert.features.dataset import Dataset
from soxl_alert.models.baselines import CHART_GROUPS, LogReg, TreeModel, make_models
from soxl_alert.validation import metrics as M
from soxl_alert.validation.splits import walk_forward_years


def regimes(features: pd.DataFrame) -> pd.DataFrame:
    """Regimes known at t (no fitting): volatility tercile from the 252-session rank of rv_20,
    and trend from the close vs its 200-session SMA."""
    rank = features["rv_20_rank_252"]
    vol = pd.Series(
        np.select(
            [rank <= 1 / 3, rank <= 2 / 3, rank > 2 / 3],
            ["low_vol", "mid_vol", "high_vol"],
            "unknown",
        ),
        index=features.index,
    )
    trend = pd.Series(
        np.select(
            [features["close_vs_ma200"] > 0, features["close_vs_ma200"] <= 0],
            ["uptrend", "downtrend"],
            "unknown",
        ),
        index=features.index,
    )
    return pd.DataFrame({"vol": vol, "trend": trend})


def evaluate_target(
    ds: Dataset,
    scenario: str,
    h: int,
    direction: str,
    cfg: dict,
    models: Callable[[], list] | None = None,
    keep_predictions: bool = False,
) -> dict:
    """``models`` builds a fresh list of models per fold (default: the Phase 3 ladder). The list
    must contain ``naive``, which the bootstrap and Brier skill compare against."""
    lab = ds.labels
    y_all = lab[f"{scenario}__h{h}__{direction}"]
    rows = ds.dev_mask & y_all.notna()
    idx = ds.features.index[rows.to_numpy()]
    X = ds.features.loc[idx]
    y = y_all.loc[idx].astype(int).to_numpy()
    t1 = lab[f"{scenario}__h{h}__t1"].loc[idx]
    folds = walk_forward_years(idx, t1, cfg["test_years"])
    chart_cols = [s.name for s in ds.specs if s.group in CHART_GROUPS]
    tree_params = cfg.get("tree_params")
    if models is None:
        models = lambda: make_models(chart_cols, cfg["logreg_C"], tree_params)  # noqa: E731
    names = [m.name for m in models()]
    oof = {n: np.full(len(idx), np.nan) for n in names}
    alerts = {n: np.zeros(len(idx), bool) for n in names}
    fold_info, coefs, importances = [], [], {}
    for fold in folds:
        info = fold.describe(idx)
        info["purged"] = int(fold.test[0] - len(fold.train))
        info["test_prevalence"] = float(y[fold.test].mean())
        info["thresholds"] = {}
        for model in models():
            Xtr, ytr = X.iloc[fold.train], y[fold.train]
            model.fit(Xtr, ytr)
            thr = M.rate_matched_threshold(model.predict_proba(Xtr), ytr)
            p = model.predict_proba(X.iloc[fold.test])
            oof[model.name][fold.test] = p
            if thr is not None:
                alerts[model.name][fold.test] = p >= thr
            info["thresholds"][model.name] = thr
            if isinstance(model, LogReg) and model.name == "logreg_all":
                coefs.append(model.coefficients())
            if isinstance(model, TreeModel):
                importances.setdefault(model.name, []).append(model.importances())
        fold_info.append(info)

    test = np.concatenate([f.test for f in folds])
    yt = y[test]
    dates = idx[test]
    if dates.max() >= pd.Timestamp(ds.periods.final_oos_start):
        raise AssertionError("evaluation touched the final OOS period")
    exc = M.excursions(ds.prices, h).loc[dates]
    first = lab.get(f"{scenario}__h{h}__first_{direction}")
    lead = first.loc[dates] if first is not None else pd.Series(float(h), index=dates)

    results = {}
    brier_naive = M.brier(yt, oof["naive"][test])
    for n in names:
        p = oof[n][test]
        rel, ece = M.reliability(yt, p)
        a = alerts[n][test]
        am = M.alert_metrics(yt, a)
        tp = a & (yt == 1)
        am["lead_time_mean"] = float(lead[tp].mean()) if tp.any() else float("nan")
        am["lead_time_median"] = float(lead[tp].median()) if tp.any() else float("nan")
        am["after_alert_max_up_median"] = (
            float(exc["max_up"][a].median()) if a.any() else float("nan")
        )
        am["after_alert_max_down_median"] = (
            float(exc["max_down"][a].median()) if a.any() else float("nan")
        )
        bs = M.brier(yt, p)
        results[n] = {
            "pr_auc": M.pr_auc(yt, p),
            "roc_auc": M.roc_auc(yt, p),
            "brier": bs,
            "brier_skill_vs_naive": 1 - bs / brier_naive if brier_naive > 0 else float("nan"),
            "ece": ece,
            "alerts": am,
        }
        if n == "logreg_all":
            results[n]["reliability"] = rel.round(4).to_dict(orient="records")

    ci = M.block_bootstrap_ci(
        yt,
        {n: oof[n][test] for n in names},
        M.pr_auc,
        cfg["bootstrap_reps"],
        cfg["bootstrap_block"],
        cfg["seed"],
        baseline="naive",
    )
    for n in names:
        results[n]["pr_auc_ci90"] = ci[n]

    by_year = {}
    for year in cfg["test_years"]:
        m = dates.year == year
        by_year[str(year)] = {"n": int(m.sum()), "prevalence": float(yt[m].mean())}
        by_year[str(year)] |= {n: M.pr_auc(yt[m], oof[n][test][m]) for n in names}
    reg = regimes(ds.features).loc[dates]
    by_regime = {}
    for col in ("vol", "trend"):
        for value in sorted(reg[col].unique()):
            m = (reg[col] == value).to_numpy()
            by_regime[value] = {"n": int(m.sum()), "prevalence": float(yt[m].mean())}
            by_regime[value] |= {n: M.pr_auc(yt[m], oof[n][test][m]) for n in names}
    mean_coef = pd.concat(coefs, axis=1).mean(axis=1) if coefs else pd.Series(dtype=float)
    top = mean_coef.reindex(mean_coef.abs().sort_values(ascending=False).index).head(10)
    top_imp = {}
    for name, series in importances.items():
        mean_imp = pd.concat(series, axis=1).mean(axis=1).sort_values(ascending=False).head(10)
        top_imp[name] = {k: round(float(v), 4) for k, v in mean_imp.items()}
    out = {
        "scenario": scenario,
        "horizon": h,
        "direction": direction,
        "n_rows": int(len(idx)),
        "n_test": int(len(test)),
        "test_prevalence": float(yt.mean()),
        "test_events": int(yt.sum()),
        "folds": fold_info,
        "models": results,
        "by_year": by_year,
        "by_regime": by_regime,
        "logreg_all_top_coefficients": {k: round(float(v), 4) for k, v in top.items()},
        "tree_top_importances": top_imp,
        "test_period": [str(dates.min().date()), str(dates.max().date())],
    }
    if keep_predictions:
        out["_y"] = yt
        out["_pred"] = {n: oof[n][test] for n in names}
        out["_dates"] = dates
    return out


def run(ds: Dataset, cfg: dict) -> dict:
    out = {}
    for sc in ds.scenarios:
        for h in ds.horizons:
            for direction in ("up", "down"):
                out[f"{sc.name}__h{h}__{direction}"] = evaluate_target(
                    ds, sc.name, h, direction, cfg
                )
    return out
