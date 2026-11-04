"""Scores of pooled outer predictions: metrics, moving-block bootstrap, Holm and BH."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from soxl_alert.optimize.calibration import slope_intercept
from soxl_alert.validation import metrics as M


def fast_ap(y, p) -> float:
    """Average precision, identical to sklearn's ``average_precision_score`` (ties grouped at
    distinct scores) but without its input validation; used inside the bootstrap loops."""
    y = np.asarray(y)
    p = np.asarray(p, dtype=float)
    n_pos = y.sum()
    if n_pos == 0 or n_pos == len(y):
        return float("nan")
    order = np.argsort(-p, kind="mergesort")
    ps, ys = p[order], y[order]
    tp = np.cumsum(ys)
    fp = np.cumsum(1 - ys)
    last = np.r_[ps[1:] != ps[:-1], True]
    tp_g, fp_g = tp[last], fp[last]
    return float(((tp_g / (tp_g + fp_g)) * np.diff(np.r_[0, tp_g])).sum() / n_pos)


def block_indices(n: int, reps: int, block: int, seed: int) -> np.ndarray:
    """``reps`` x ``n`` row indices of a moving-block bootstrap (same scheme as Phase 3)."""
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    out = np.empty((reps, n), dtype=np.int64)
    for r in range(reps):
        starts = rng.integers(0, max(n - block, 1), n_blocks)
        out[r] = (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]
    return out


def model_metrics(y, p, p_naive) -> dict:
    y, p = np.asarray(y, int), np.asarray(p, float)
    _, ece = M.reliability(y, p)
    bs, bn = M.brier(y, p), M.brier(y, p_naive)
    return {
        "pr_auc": M.pr_auc(y, p),
        "roc_auc": M.roc_auc(y, p),
        "brier": bs,
        "brier_skill_vs_naive": 1 - bs / bn if bn > 0 else float("nan"),
        "ece": ece,
        **slope_intercept(y, p),
    }


def bootstrap(
    y,
    preds: dict[str, np.ndarray],
    pairs: list[tuple[str, str]],
    idx: np.ndarray,
    naive: str = "naive",
    brier_for: tuple[str, ...] = (),
) -> dict:
    """PR-AUC 90 % intervals per model; for each (model, reference) pair the PR-AUC difference's
    interval and one-sided P(diff <= 0); Brier-skill intervals for ``brier_for``."""
    y = np.asarray(y, int)
    pr = {k: [] for k in preds}
    bss = {k: [] for k in brier_for}
    for row in idx:
        yy = y[row]
        for k, v in preds.items():
            pr[k].append(fast_ap(yy, v[row]))
        if brier_for:
            bn = float(np.mean((preds[naive][row] - yy) ** 2))
            for k in brier_for:
                bk = float(np.mean((preds[k][row] - yy) ** 2))
                bss[k].append(1 - bk / bn if bn > 0 else np.nan)
    pr = {k: np.asarray(v, float) for k, v in pr.items()}
    out = {"pr_auc": {k: _ci(v) for k, v in pr.items()}, "diff": {}, "brier_skill": {}}
    for a, b in pairs:
        d = pr[a] - pr[b]
        out["diff"][f"{a}-{b}"] = {**_ci(d), "p_le_0": float(np.nanmean(d <= 0))}
    for k, v in bss.items():
        out["brier_skill"][k] = _ci(np.asarray(v, float))
    return out


def _ci(v: np.ndarray) -> dict:
    return {"lo": float(np.nanquantile(v, 0.05)), "hi": float(np.nanquantile(v, 0.95))}


def holm(p: list[float]) -> list[float]:
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i])
    out, running = [0.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        out[i] = running
    return out


def bh(p: list[float]) -> list[float]:
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i], reverse=True)
    out, running = [0.0] * m, 1.0
    for rank, i in enumerate(order):
        running = min(running, p[i] * m / (m - rank))
        out[i] = running
    return out


def by_group(y, preds: dict[str, np.ndarray], groups: pd.Series, main: str) -> dict:
    y = np.asarray(y, int)
    out = {}
    for g in sorted(groups.unique()):
        m = (groups == g).to_numpy()
        prev = float(y[m].mean()) if m.any() else float("nan")
        row = {"n": int(m.sum()), "events": int(y[m].sum()), "prevalence": prev}
        for k, v in preds.items():
            row[k] = M.pr_auc(y[m], v[m])
        row["lift"] = row[main] / prev if prev > 0 else float("nan")
        out[str(g)] = row
    return out


def direction_auc(score, is_up) -> float:
    is_up = np.asarray(is_up, int)
    if not 0 < is_up.sum() < len(is_up):
        return float("nan")
    return float(roc_auc_score(is_up, score))
