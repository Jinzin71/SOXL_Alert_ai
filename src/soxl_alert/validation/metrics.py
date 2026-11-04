"""Evaluation metrics for binary event probabilities (plan sections 6-7).

Accuracy is deliberately absent: with event rates of 3-30 % it rewards predicting "no event".
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def pr_auc(y, p) -> float:
    y = np.asarray(y)
    return float(average_precision_score(y, p)) if 0 < y.sum() < len(y) else float("nan")


def roc_auc(y, p) -> float:
    y = np.asarray(y)
    return float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else float("nan")


def brier(y, p) -> float:
    return float(brier_score_loss(np.asarray(y), np.asarray(p)))


def reliability(y, p, bins: int = 10) -> tuple[pd.DataFrame, float]:
    """Quantile-binned reliability table and expected calibration error (ECE)."""
    df = pd.DataFrame({"y": np.asarray(y, dtype=float), "p": np.asarray(p, dtype=float)})
    n_unique = df["p"].nunique()
    q = min(bins, n_unique)
    if q < 2:
        df["bin"] = 0
    else:
        df["bin"] = pd.qcut(df["p"].rank(method="first"), q, labels=False)
    t = df.groupby("bin").agg(n=("y", "size"), mean_p=("p", "mean"), event_rate=("y", "mean"))
    ece = float((t["n"] * (t["mean_p"] - t["event_rate"]).abs()).sum() / t["n"].sum())
    return t.reset_index(drop=True), ece


def rate_matched_threshold(p_train: np.ndarray, y_train: np.ndarray) -> float | None:
    """Alert threshold from TRAINING predictions: alert on the top share of rows equal to the
    training event rate. None for a constant predictor (it cannot rank rows)."""
    p_train = np.asarray(p_train, dtype=float)
    if np.unique(p_train).size < 2:
        return None
    rate = float(np.mean(y_train))
    return float(np.quantile(p_train, 1 - rate))


def alert_metrics(y, alerts) -> dict:
    """Confusion counts and alert-level precision/recall/F1 for boolean ``alerts``."""
    y = np.asarray(y, dtype=int)
    alert = np.asarray(alerts, dtype=bool)
    tp = int((alert & (y == 1)).sum())
    fp = int((alert & (y == 0)).sum())
    fn = int((~alert & (y == 1)).sum())
    tn = int((~alert & (y == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else float("nan")
    recall = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if tp else 0.0
    return {
        "n_alerts": int(alert.sum()),
        "alert_rate": float(alert.mean()),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def excursions(ohlc: pd.DataFrame, h: int) -> pd.DataFrame:
    """Max favourable/adverse moves after the close of t within t+1..t+h (MFE/MAE inputs):
    ``max_up`` = max(H[t+1..t+h])/C[t]-1, ``max_down`` = min(L[t+1..t+h])/C[t]-1."""
    c = ohlc["close"]
    max_up = ohlc["high"].rolling(h).max().shift(-h) / c - 1
    max_down = ohlc["low"].rolling(h).min().shift(-h) / c - 1
    return pd.DataFrame({"max_up": max_up, "max_down": max_down})


def block_bootstrap_ci(
    y,
    p_by_model: dict[str, np.ndarray],
    metric=pr_auc,
    reps: int = 500,
    block: int = 20,
    seed: int = 0,
    baseline: str | None = None,
) -> dict[str, dict]:
    """Moving-block bootstrap (rows in time order) 90 % intervals for each model's metric, and
    for its difference from ``baseline``. The same resampled rows are used for every model."""
    y = np.asarray(y)
    n = len(y)
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    draws = {k: [] for k in p_by_model}
    diffs = {k: [] for k in p_by_model if baseline and k != baseline}
    for _ in range(reps):
        starts = rng.integers(0, max(n - block, 1), n_blocks)
        idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]
        values = {k: metric(y[idx], np.asarray(v)[idx]) for k, v in p_by_model.items()}
        for k, v in values.items():
            draws[k].append(v)
        for k in diffs:
            diffs[k].append(values[k] - values[baseline])
    out = {}
    for k, v in draws.items():
        v = np.asarray(v, dtype=float)
        out[k] = {"lo": float(np.nanquantile(v, 0.05)), "hi": float(np.nanquantile(v, 0.95))}
        if k in diffs:
            d = np.asarray(diffs[k], dtype=float)
            out[k]["diff_lo"] = float(np.nanquantile(d, 0.05))
            out[k]["diff_hi"] = float(np.nanquantile(d, 0.95))
            out[k]["p_diff_le_0"] = float(np.nanmean(d <= 0))
    return out
