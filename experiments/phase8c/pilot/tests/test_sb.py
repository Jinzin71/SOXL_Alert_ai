"""Stationary bootstrap block implementation vs the position-wise reference.

Criteria fixed before running (decision record section 13 request): on fixed
synthetic series, N = 100,000 bootstrap means per implementation with independent
seeds; for each of mean, standard deviation, 5% and 95% quantiles the difference
must satisfy |diff| <= Z_CRIT x SE_diff, with
  SE_diff(mean) = sqrt(2) sd / sqrt(N)
  SE_diff(sd)   = sd / sqrt(N)                       (normal approximation)
  SE_diff(q)    = sqrt(2) sqrt(q (1 - q) / N) sd / phi(Phi^-1(q))
and the block implementation's mean must be within Z_CRIT sd / sqrt(N) of the
series mean (the circular stationary bootstrap is unbiased for it).
"""

import math

import numpy as np
from scipy.stats import norm

from experiments.phase8c.pilot import kernels as pk

N = 100_000
CHUNK = 5_000
Z_CRIT = 4.0
CONFIGS = ((504, 20), (504, 40), (200, 20), (200, 40))


def series(n, seed):
    rng = np.random.default_rng(seed)
    e = rng.standard_normal(n)
    out = np.empty(n)
    out[0] = e[0]
    for i in range(1, n):
        out[i] = 0.3 * out[i - 1] + e[i]
    return out


def draws(fn, x, L, seed):
    rng = np.random.default_rng(seed)
    return np.concatenate([fn(x, L, CHUNK, rng) for _ in range(N // CHUNK)])


def test_block_sum_hand_values():
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    starts = np.array([[3, 0, 4]])
    eff = np.array([[3, 1, 1]])
    # blocks: x[3], x[4], x[0] | x[0] | x[4]  -> 4 + 5 + 1 + 1 + 5 = 16
    assert circ(x, starts, eff) == 16.0
    # a block longer than n wraps whole copies: start 2, length 12 -> 2 x 15 + (3 + 4)
    assert pk.circular_block_sums(x, np.array([[2]]), np.array([[12]]))[0, 0] == 37.0


def circ(x, starts, eff):
    return float(pk.circular_block_sums(x, starts, eff).sum())


def test_block_draws_cover_n_exactly():
    rng = np.random.default_rng(3)
    starts, eff = pk.sb_block_draws(37, 40, 500, rng)
    assert np.all(eff.sum(axis=1) == 37) and eff.min() >= 0
    assert starts.min() >= 0 and starts.max() < 37


def test_block_equals_positionwise_given_same_blocks():
    rng = np.random.default_rng(4)
    x = rng.standard_normal(50)
    starts, eff = pk.sb_block_draws(50, 7, 20, rng)
    for b in range(20):
        idx = np.concatenate(
            [(s + np.arange(e)) % 50 for s, e in zip(starts[b], eff[b], strict=True)]
        )
        assert idx.size == 50
        assert math.isclose(
            x[idx].sum(),
            pk.circular_block_sums(x, starts[b], eff[b]).sum(),
            rel_tol=0,
            abs_tol=1e-9,
        )


def test_distribution_matches_reference():
    for k, (n, L) in enumerate(CONFIGS):
        x = series(n, 100 + k)
        new = draws(pk.sb_means, x, L, 200 + k)
        ref = draws(pk.sb_means_positionwise, x, L, 300 + k)
        sd = ref.std(ddof=1)
        assert abs(new.mean() - ref.mean()) <= Z_CRIT * math.sqrt(2) * sd / math.sqrt(N)
        assert abs(new.std(ddof=1) - sd) <= Z_CRIT * sd / math.sqrt(N)
        for q in (0.05, 0.95):
            se = math.sqrt(2) * math.sqrt(q * (1 - q) / N) * sd / norm.pdf(norm.ppf(q))
            assert abs(np.quantile(new, q) - np.quantile(ref, q)) <= Z_CRIT * se
        assert abs(new.mean() - x.mean()) <= Z_CRIT * sd / math.sqrt(N)
