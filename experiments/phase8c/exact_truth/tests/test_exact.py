"""Fast tests for the exact-truth kernels (coarse grids, synthetic inputs, no values printed)."""

import math

import numpy as np

from experiments.phase8c.dg import forbidden_check
from experiments.phase8c.exact_truth.kernels import Exact, Grid, d2_mask, distort
from experiments.phase8c.exact_truth.montecarlo import gen_windows
from experiments.phase8c.exact_truth.targeting import (
    NON_MONOTONE,
    OK,
    STRUCTURALLY_UNREACHABLE,
    solve,
)

COARSE = Grid(n_z=1201, n_gh=24, n_x=1201)
AR = {"kind": "ar", "rho": 0.7, "sigma": 0.4, "rate": 0.15}
RS = {
    "kind": "rs",
    "rho": 0.8,
    "sigma": 0.4,
    "rate": 0.15,
    "kappa": 2.0,
    "p_ct": 0.02,
    "p_tc": 0.05,
}


def test_static_check_clean():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    assert forbidden_check.check_package(root) == []


def test_identity_discrete():
    # info cells with conditional distributions of pi; m = E[pi | cell]
    pis = [np.array([0.1, 0.3]), np.array([0.2, 0.6])]
    probs = [np.array([0.5, 0.5]), np.array([0.25, 0.75])]
    cell_p = np.array([0.4, 0.6])
    m = np.array([(pp * p).sum() for pp, p in zip(probs, pis, strict=True)])
    f = m * 1.3 + 0.01
    lhs = sum(
        cell_p[i] * (probs[i] * ((f[i] - pis[i]) ** 2 - (m[i] - pis[i]) ** 2)).sum()
        for i in range(2)
    )
    rhs = sum(cell_p[i] * (f[i] - m[i]) ** 2 for i in range(2))
    assert abs(lhs - rhs) < 1e-15


def test_solve_a_hits_rate():
    for proc in (AR, RS):
        ex = Exact(proc, COARSE)
        assert abs(ex.mean_pi(ex.a) - proc["rate"]) < 1e-9


def test_neutral_distortion_zero_loss():
    ex = Exact(AR, COARSE)
    assert abs(ex.loss(0.6, "F1", 1.0)) < 1e-15 and abs(ex.loss(0.6, "F4", 1.0)) < 1e-15
    assert ex.loss(0.6, "F1", 1.3) > 0


def test_distort_direction():
    p = np.linspace(0.05, 0.45, 9)
    assert np.all(distort(p, "F1", 1.5, 0.15) > p) and np.all(distort(p, "F2", 0.6, 0.15) < p)


def test_d1_fraction_and_d2_null():
    ex = Exact(RS, COARSE)
    full = ex.loss(0.6, "F3", 1.3)
    assert math.isclose(ex.truth_d1(0.6, "F3", 1.3, 10), 0.5 * full)
    assert math.isclose(ex.truth_d1(0.6, "F3", 1.3, 9), 5 / 9 * full)
    assert ex.truth_d2(0.6, 12) == 0.0


def test_d2_mask_boundaries():
    # one window, onset 5; only the 3 rows before onset are partial; no wrap at the end
    assert d2_mask(0, 10) == (1.0, 1.0, 1.0)
    assert d2_mask(1, 10) == (1.0, 1.0, 1.0)
    assert d2_mask(2, 10) == (1.0, 1.0, 1.5)
    assert d2_mask(3, 10) == (1.0, 1.5, 1.5)
    assert d2_mask(4, 10) == (1.5, 1.5, 1.5)
    assert d2_mask(8, 10) == (1.5, 1.5, 1.5)
    assert d2_mask(9, 10) == (1.5, 1.5, 1.5)


def test_d2_after_onset_only():
    # comparator undistorted before onset: those rows contribute 0, so the window
    # truth is frac x (full-mask difference)
    ex = Exact(RS, COARSE)
    s, w = 0.6, 12
    base = ex.p0_tab(s)
    full = ex.p0_tab(s, (1.5, 1.5, 1.5))
    vals = [
        (distort(base[r], "F1", 1.4, RS["rate"]) - full[r]) ** 2 - (base[r] - full[r]) ** 2
        for r in range(ex.nr)
    ]
    expected = (w - w // 2) / w * ex.expect(s, vals)
    assert math.isclose(ex.truth_d2(s, w, "F1", 1.4), expected, rel_tol=1e-12, abs_tol=1e-16)


def test_f4_bound_is_var_p0():
    ex = Exact(RS, COARSE)
    assert abs(ex.loss(0.6, "F4", 0.0) - ex.var_p0(0.6)) < 1e-12
    assert abs(ex.mean_p0(0.6) - RS["rate"]) < 1e-6  # coarse grid
    assert ex.loss(0.6, "F4", 0.0) > ex.loss(0.6, "F4", 0.3) > ex.loss(0.6, "F4", 0.7)


def test_targeting_rule():
    # monotone from neutral
    r = solve(lambda k: (k - 1.0) ** 2, "F1", 4.0)
    assert r["status"] == OK and abs(r["strength"] - 3.0) < 1e-9 and r["grid_min_index"] == 0
    # dip then rise: root taken on the rising branch after the minimum
    r = solve(lambda k: (k - 2.0) ** 2 - 1.0, "F1", 0.5)
    assert r["status"] == OK and r["min_negative"] and r["strength"] > 2.0
    assert abs((r["strength"] - 2.0) ** 2 - 1.5) < 1e-9
    # target beyond the end of the range
    assert solve(lambda k: k - 1.0, "F3", 2.5)["status"] == STRUCTURALLY_UNREACHABLE

    # not increasing after the minimum
    def bumpy(k):
        return (k - 1.2) ** 2 - 0.3 * math.exp(-(((k - 2.3) / 0.05) ** 2))

    assert solve(bumpy, "F3", 0.1)["status"] == NON_MONOTONE


def test_window_structure():
    rng = np.random.default_rng(0)
    z, r = gen_windows(rng, 64, 23, RS)
    assert z.shape == (64, 23) and r.shape == (64, 23)
    assert set(np.unique(r)) <= {0, 1}


def test_unobserved_equals_observed_for_ar():
    ex = Exact(AR, COARSE)
    assert abs(ex.truth_new_only_observes(0.6)) < 1e-15
