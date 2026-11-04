"""Controls on a finished nested result (docs/phase5_plan.md sections 6 and 8).

All of them keep each outer fold's chosen specification fixed and only refit, so they measure the
model, not the selection. The statistic is the pooled outer PR-AUC of raw predictions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from soxl_alert.optimize.nested import OuterFold, refit_outer
from soxl_alert.optimize.scoring import block_indices, fast_ap
from soxl_alert.optimize.targets import TargetRows

VIX_COLUMNS = ("vix", "vix_chg_1", "vix_chg_5", "vix_rank_252")


def pooled_test(folds: list[OuterFold]) -> np.ndarray:
    return np.concatenate([of.test for of in folds])


def real_raw(result: dict) -> np.ndarray:
    return np.concatenate([np.asarray(f["raw"], float) for f in result["folds"]])


def permutation(rows: TargetRows, X, folds, result, pcfg, seed, tree_params=None) -> dict:
    """Circular shifts of the whole development label series (keeps its autocorrelation)."""
    test = pooled_test(folds)
    real = fast_ap(rows.y[test], real_raw(result))
    n = len(rows.y)
    rng = np.random.default_rng(seed)
    shifts = rng.integers(
        pcfg["permutation_min_shift"], n - pcfg["permutation_min_shift"], pcfg["permutations"]
    )
    stats = []
    for s in shifts:
        yp = np.roll(rows.y, int(s))
        p = refit_outer(rows, X, folds, result, y=yp, tree_params=tree_params)
        stats.append(fast_ap(yp[test], p))
    stats = np.asarray(stats)
    return {
        "statistic": "pooled outer PR-AUC, raw predictions",
        "real": real,
        "shifts": [int(s) for s in shifts],
        "permuted": stats.tolist(),
        "permuted_mean": float(np.nanmean(stats)),
        "permuted_q95": float(np.nanquantile(stats, 0.95)),
        "p": float((1 + np.sum(stats >= real)) / (len(stats) + 1)),
    }


def random_subsets(rows: TargetRows, X, folds, result, pcfg, seed, tree_params=None) -> dict:
    """Same model, same number of features per fold, features drawn at random from all 74."""
    test = pooled_test(folds)
    real = fast_ap(rows.y[test], real_raw(result))
    names = np.asarray(X.columns)
    stats, sizes = [], []
    for d in range(pcfg["random_subsets"]):
        rng = np.random.default_rng(seed + d)

        def cols(i, spec, rng=rng):
            k = len(spec.columns)
            sizes.append(k)
            return tuple(rng.choice(names, size=k, replace=False))

        p = refit_outer(rows, X, folds, result, columns_for=cols, tree_params=tree_params)
        stats.append(fast_ap(rows.y[test], p))
    stats = np.asarray(stats)
    return {
        "real": real,
        "random": stats.tolist(),
        "feature_counts_per_fold": sizes[: len(folds)],
        "share_at_or_above": float(np.mean(stats >= real)),
        "random_q90": float(np.quantile(stats, 0.90)),
    }


def lagged_vix(X: pd.DataFrame) -> pd.DataFrame:
    """VIX features shifted by one SOXL session: the value known a full session earlier."""
    out = X.copy()
    cols = [c for c in VIX_COLUMNS if c in out]
    out[cols] = out[cols].shift(1)
    return out


def vix(rows: TargetRows, X, folds, result, pcfg, seed, tree_params=None, X_lagged=None):
    """``X_lagged``: the lagged frame built on the full session index (then aligned), so the
    first target row keeps its previous-session value; computed from ``X`` when omitted."""
    uses = any(set(VIX_COLUMNS) & set(_columns(f, X)) for f in result["folds"])
    if not uses:
        return None
    test = pooled_test(folds)
    y = rows.y[test]
    asis = real_raw(result)
    lag_frame = lagged_vix(X) if X_lagged is None else X_lagged
    lag = refit_outer(rows, lag_frame, folds, result, tree_params=tree_params)

    def drop(i, spec):
        kept = tuple(c for c in spec.columns if c not in VIX_COLUMNS)
        return kept or tuple(c for c in X.columns if c not in VIX_COLUMNS)

    removed = refit_outer(rows, X, folds, result, columns_for=drop, tree_params=tree_params)
    prev = float(y.mean())
    ap = {"asis": fast_ap(y, asis), "lagged": fast_ap(y, lag), "removed": fast_ap(y, removed)}
    idx = block_indices(len(y), pcfg["bootstrap_reps"], pcfg["bootstrap_block"], seed)
    d_lag, d_rm = [], []
    for row in idx:
        a = fast_ap(y[row], asis[row])
        d_lag.append(fast_ap(y[row], lag[row]) - a)
        d_rm.append(fast_ap(y[row], removed[row]) - a)
    lift = {k: v / prev for k, v in ap.items()}
    excess = lift["asis"] - 1
    return {
        "pr_auc": ap,
        "lift": lift,
        "lagged_minus_asis_ci90": _ci(d_lag),
        "removed_minus_asis_ci90": _ci(d_rm),
        "lift_loss_share_removed": float((lift["asis"] - lift["removed"]) / excess)
        if excess > 0
        else float("nan"),
    }


def _columns(fold_result: dict, X) -> tuple[str, ...]:
    spec = fold_result["spec"]
    if spec["kind"] == "space":
        return tuple(spec["config"]["columns"])
    f = spec["config"]["features"]
    return tuple(X.columns) if f == "all" else tuple(f)


def _ci(v) -> dict:
    v = np.asarray(v, float)
    return {"lo": float(np.nanquantile(v, 0.05)), "hi": float(np.nanquantile(v, 0.95))}
