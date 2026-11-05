"""The 11 uncertainty methods of K9 (plan uncertainty_methods), on d only.

Every method returns one-sided bounds L_a, U_a for a in ALPHAS, or FAILED. The
coverage interval at alpha = 0.05 is (L_0.025, U_0.025). Inputs are the replicate's
d_t and a bootstrap seed; no truth, pi, q or latent path is ever passed here.
"""

import math

import numpy as np
from scipy.stats import t as student_t

from .common import ALPHAS, bootstrap_seed, rng

HAC_LAGS = {"DM_NW5": 5, "DM_NW10": 10, "DM_NW20": 20, "DM_NW40": 40}
H_HLN = 3


def family(method):
    return "HAC" if method.startswith("DM_") else "bootstrap"


def lag_of(method, n):
    if method == "DM_NWauto":
        return int(math.floor(4.0 * (n / 100.0) ** (2.0 / 9.0)))
    return HAC_LAGS[method]


def block_of(method):
    return int(method.split("_L")[1])


def hac_batch(d, methods):
    """d: (R, n). Returns {method: (L (R, 3), U (R, 3), failed (R,))}."""
    reps, n = d.shape
    dbar = d.mean(axis=1)
    xc = d - dbar[:, None]
    lags = {m: lag_of(m, n) for m in methods}
    kmax = max(lags.values())
    gam = np.empty((reps, kmax + 1))
    gam[:, 0] = (xc * xc).sum(axis=1) / n
    for k in range(1, kmax + 1):
        gam[:, k] = (xc[:, k:] * xc[:, :-k]).sum(axis=1) / n
    c_n = math.sqrt((n + 1 - 2 * H_HLN + H_HLN * (H_HLN - 1) / n) / n)
    tq = np.array([student_t.ppf(1.0 - a, n - 1) for a in ALPHAS])
    out = {}
    for m in methods:
        lag = lags[m]
        if not lag < n:
            raise ValueError("HAC validity l < n violated")
        w = 1.0 - np.arange(1, lag + 1) / (lag + 1)
        lrv = gam[:, 0] + 2.0 * (gam[:, 1 : lag + 1] * w).sum(axis=1)
        with np.errstate(invalid="ignore"):
            se = np.sqrt(np.where(lrv > 0, lrv, np.nan) / n) / c_n
        lo = dbar[:, None] - tq[None, :] * se[:, None]
        hi = dbar[:, None] + tq[None, :] * se[:, None]
        failed = ~(lrv > 0) | ~np.isfinite(lrv) | ~np.all(np.isfinite(lo), axis=1)
        failed |= ~np.all(np.isfinite(hi), axis=1)
        out[m] = (lo, hi, failed)
    return out


def mbb_means(x, block, reps, g):
    """Non-circular moving blocks: starts uniform on 1..n-L+1, ceil(n/L) blocks
    concatenated and truncated to n (prefix sums)."""
    n = x.size
    nb = -(-n // block)
    last = n - (nb - 1) * block
    cs = np.concatenate(([0.0], np.cumsum(x)))
    starts = g.integers(0, n - block + 1, size=(reps, nb))
    full = cs[starts[:, :-1] + block] - cs[starts[:, :-1]]
    tail = cs[starts[:, -1] + last] - cs[starts[:, -1]]
    return (full.sum(axis=1) + tail) / n


def sb_means(x, mean_block, reps, g):
    """Circular stationary bootstrap: start ~ Uniform{1..n}, lengths ~ Geometric(1/L)
    on {1, 2, ...}, circular wrap, concatenated to n values; mean. Same algorithm as
    the pilot r2 kernel (circular cumulative sums)."""
    n = x.size
    k = int(math.ceil(n / mean_block + 6.0 * math.sqrt(n / mean_block) + 10))
    lengths = g.geometric(1.0 / mean_block, size=(reps, k))
    starts = g.integers(0, n, size=(reps, k))
    while lengths.sum(axis=1).min() < n:
        lengths = np.concatenate([lengths, g.geometric(1.0 / mean_block, size=(reps, k))], 1)
        starts = np.concatenate([starts, g.integers(0, n, size=(reps, k))], 1)
    before = np.cumsum(lengths, axis=1) - lengths
    eff = np.clip(n - before, 0, lengths)
    cs2 = np.concatenate(([0.0], np.cumsum(np.concatenate((x, x)))))
    whole = eff // n
    rem = eff - whole * n
    sums = whole * cs2[n] + (cs2[starts + rem] - cs2[starts])
    return sums.sum(axis=1) / n


def bootstrap_bounds(x, method, B, seed):
    """Type-7 quantiles of B resampled means: L_a = q(a), U_a = q(1 - a)."""
    L = block_of(method)
    if L > x.size:
        raise ValueError("bootstrap validity L_b <= n violated")
    g = rng(seed)
    means = mbb_means(x, L, B, g) if method.startswith("MBB") else sb_means(x, L, B, g)
    probs = [a for a in ALPHAS] + [1.0 - a for a in ALPHAS]
    qv = np.quantile(means, probs, method="linear")
    lo, hi = qv[: len(ALPHAS)], qv[len(ALPHAS) :]
    failed = not (np.all(np.isfinite(means)) and np.all(np.isfinite(qv)))
    return lo, hi, failed


def run_methods(d, methods, B, rep_seeds):
    """d: (R, n); returns lo, hi (R, M, 3) and failed (R, M) in the order of `methods`."""
    reps = d.shape[0]
    nm = len(methods)
    lo = np.full((reps, nm, len(ALPHAS)), np.nan)
    hi = np.full((reps, nm, len(ALPHAS)), np.nan)
    failed = np.zeros((reps, nm), dtype=bool)
    finite = np.all(np.isfinite(d), axis=1)
    hac = [m for m in methods if family(m) == "HAC"]
    if hac:
        res = hac_batch(np.where(finite[:, None], d, 0.0), hac)
        for m in hac:
            j = methods.index(m)
            lo[:, j], hi[:, j], failed[:, j] = res[m]
    for j, m in enumerate(methods):
        if family(m) == "HAC":
            continue
        for i in range(reps):
            if not finite[i]:
                continue
            lo[i, j], hi[i, j], failed[i, j] = bootstrap_bounds(
                d[i], m, B, bootstrap_seed(rep_seeds[i], m)
            )
    failed[~finite, :] = True
    lo[failed] = np.nan
    hi[failed] = np.nan
    return lo, hi, failed
