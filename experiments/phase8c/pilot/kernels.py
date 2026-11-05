"""Pilot P kernels (K17): timing-only implementations on synthetic inputs.

These follow the plan's method definitions closely enough to cost the same work
(HAC Bartlett long-run variance with the HLN factor, non-circular moving block
bootstrap, circular stationary bootstrap, type-7 quantiles), but they return
nothing that is recorded: the pilot keeps wall times and operation counts only.
No PASS/FAIL, size, power or decision logic exists here.
"""

import math

import numpy as np
from scipy.signal import lfilter
from scipy.stats import t as student_t

from ..exact_truth.kernels import base_q, distort


def lrv_bartlett_bounds(x, lag, alpha=0.05, h=3):
    n = x.size
    xc = x - x.mean()
    g0 = float(xc @ xc) / n
    lrv = g0
    for k in range(1, lag + 1):
        lrv += 2.0 * (1.0 - k / (lag + 1)) * float(xc[k:] @ xc[:-k]) / n
    c_n = math.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    se = math.sqrt(max(lrv, 0.0) / n) / c_n
    q = student_t.ppf(1 - alpha, n - 1)
    m = float(x.mean())
    return m - q * se, m + q * se


def auto_lag(n):
    return int(math.floor(4.0 * (n / 100.0) ** (2.0 / 9.0)))


def mbb_means(x, block, reps, rng):
    """Non-circular moving blocks, ceil(n/L) blocks truncated to n, via prefix sums."""
    n = x.size
    nb = -(-n // block)
    last = n - (nb - 1) * block
    cs = np.concatenate(([0.0], np.cumsum(x)))
    starts = rng.integers(0, n - block + 1, size=(reps, nb))
    full = cs[starts[:, :-1] + block] - cs[starts[:, :-1]]
    tail = cs[starts[:, -1] + last] - cs[starts[:, -1]]
    return (full.sum(axis=1) + tail) / n


def sb_means_positionwise(x, mean_block, reps, rng):
    """Reference (r1) stationary bootstrap: a new block starts with probability 1/L at
    each position; kept only to test the block implementation against it."""
    n = x.size
    pos = np.arange(n)
    new = rng.random((reps, n)) < 1.0 / mean_block
    new[:, 0] = True
    starts = rng.integers(0, n, size=(reps, n))
    last_new = np.maximum.accumulate(np.where(new, pos, 0), axis=1)
    start_at = np.take_along_axis(starts, last_new, axis=1)
    idx = (start_at + (pos - last_new)) % n
    return x[idx].mean(axis=1)


def sb_block_draws(n, mean_block, reps, rng):
    """Block starts ~ Uniform{0..n-1} and lengths ~ Geometric(1/L) on {1, 2, ...},
    drawn until every replicate covers n values; the last block is truncated."""
    k = int(math.ceil(n / mean_block + 6.0 * math.sqrt(n / mean_block) + 10))
    lengths = rng.geometric(1.0 / mean_block, size=(reps, k))
    starts = rng.integers(0, n, size=(reps, k))
    while True:
        total = lengths.sum(axis=1)
        if total.min() >= n:
            break
        lengths = np.concatenate([lengths, rng.geometric(1.0 / mean_block, size=(reps, k))], 1)
        starts = np.concatenate([starts, rng.integers(0, n, size=(reps, k))], 1)
    before = np.cumsum(lengths, axis=1) - lengths
    eff = np.clip(n - before, 0, lengths)
    return starts, eff


def circular_block_sums(x, starts, eff):
    """Sum of x over circular blocks (start, length) via a doubled prefix sum; a block
    longer than n wraps whole copies of the series."""
    n = x.size
    cs2 = np.concatenate(([0.0], np.cumsum(np.concatenate((x, x)))))
    total = cs2[n]
    whole = eff // n
    rem = eff - whole * n
    return whole * total + (cs2[starts + rem] - cs2[starts])


def sb_means(x, mean_block, reps, rng):
    """Circular stationary bootstrap (Politis-Romano 1994) as in the plan: start ~
    Uniform{1..n}, block lengths ~ Geometric(p = 1/L) on {1, 2, ...}, circular wrap,
    blocks concatenated until n values; statistic = mean. Block sums by circular
    cumulative sums (O(reps x n / L) instead of O(reps x n) gathers)."""
    starts, eff = sb_block_draws(x.size, mean_block, reps, rng)
    return circular_block_sums(x, starts, eff).sum(axis=1) / x.size


def quantile_bounds(means, alpha=0.05):
    return np.quantile(means, [alpha, 1 - alpha], method="linear")


def replicate_generation(rng, proc, a, tab_x, tabs, n, rows_before, label_rows, s=0.5, rate=0.13):
    """One replicate's synthetic work: latent path and regimes over all rows, q and pi,
    two noisy observations, two table lookups and one distortion on the n evaluation
    rows, and one uniform draw per label row (development + evaluation). The uniform
    draws stand in for the label cost; no label is formed."""
    rows = rows_before + n + 3
    rho = proc["rho"]
    e = math.sqrt(1.0 - rho * rho) * rng.standard_normal(rows)
    e[0] = rng.standard_normal()
    z = lfilter([1.0], [1.0, -rho], e)
    r = np.zeros(rows, dtype=np.int8)
    if proc["kind"] == "rs":
        p_ct, p_tc = proc["p_ct"], proc["p_tc"]
        state = 1 if rng.random() < p_ct / (p_ct + p_tc) else 0
        pos = 0
        while pos < rows:
            length = int(rng.geometric(p_tc if state == 1 else p_ct))
            r[pos : pos + length] = state
            pos += length
            state = 1 - state
    q = base_q(z, r, a, proc)
    pi = 1.0 - (1.0 - q[1:-2]) * (1.0 - q[2:-1]) * (1.0 - q[3:])
    lo = rows_before
    zn, rn, pin = z[lo : lo + n], r[lo : lo + n], pi[lo : lo + n]
    preds = []
    for _ in range(2):
        x = zn + s * rng.standard_normal(n)
        p = np.empty_like(x)
        for reg, tab in enumerate(tabs):
            msk = rn == reg
            p[msk] = np.interp(x[msk], tab_x, tab)
        preds.append(p)
    comp = distort(preds[1], "F1", 1.3, rate)
    u = rng.random(label_rows)
    return pin, preds[0], comp, u
