"""Alert tiers from a reference score distribution (docs/phase6_plan.md section 4).

t(q) = min{ s in S : #{x in S : x >= s} <= q * n }: the smallest reference value at or above which
at most a share q of the reference lies. Ties that would push the share above q move the threshold
up to the next distinct value; if even the maximum's ties exceed q, t(q) = +inf (empty tier).
A score equal to a threshold belongs to the higher tier. NaN scores are ABSTAIN.
"""

from __future__ import annotations

import math

import numpy as np

from soxl_alert.live.guard import refuse_training

ABSTAIN, NORMAL, WATCH, WARNING, HIGH_ALERT = -1, 0, 1, 2, 3
NAMES = {
    ABSTAIN: "ABSTAIN",
    NORMAL: "NORMAL",
    WATCH: "WATCH",
    WARNING: "WARNING",
    HIGH_ALERT: "HIGH ALERT",
}


def threshold(reference, q: float) -> float:
    refuse_training("threshold choice", reference)
    ref = np.asarray(reference, dtype=float)
    ref = ref[~np.isnan(ref)]
    n = len(ref)
    if n == 0:
        raise ValueError("empty reference distribution")
    allowed = math.floor(q * n + 1e-9)
    if allowed <= 0:
        return math.inf
    desc = np.sort(ref)[::-1]
    v = desc[allowed - 1]
    if (ref >= v).sum() <= allowed:
        return float(v)
    larger = desc[desc > v]
    return float(larger.min()) if len(larger) else math.inf


def thresholds(reference, r: float, tiers: dict) -> dict[str, float]:
    """Thresholds of the three upper tiers for alert rate r (tiers: multiples of r)."""
    return {name: threshold(reference, mult * r) for name, mult in tiers.items()}


def assign(scores, thr: dict[str, float]) -> np.ndarray:
    x = np.asarray(scores, dtype=float)
    out = np.full(len(x), NORMAL, dtype=int)
    valid = ~np.isnan(x)
    out[valid & (x >= thr["watch"])] = WATCH
    out[valid & (x >= thr["warning"])] = WARNING
    out[valid & (x >= thr["high_alert"])] = HIGH_ALERT
    out[~valid] = ABSTAIN
    return out


def is_alert(tier: np.ndarray) -> np.ndarray:
    return np.asarray(tier) >= WARNING


def alert_rate(tier: np.ndarray) -> float:
    """(WARNING + HIGH ALERT days) / (days that are not ABSTAIN)."""
    t = np.asarray(tier)
    valid = t != ABSTAIN
    return float(is_alert(t)[valid].mean()) if valid.any() else float("nan")
