"""Fast tests for the exact-truth kernels (coarse grids, synthetic inputs, no values printed)."""

import math

import numpy as np

from experiments.phase8c.dg import forbidden_check
from experiments.phase8c.exact_truth.kernels import Exact, Grid, d2_mask, distort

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
    assert d2_mask(0, 10) == (1.0, 1.0, 1.0)
    assert d2_mask(2, 10) == (1.0, 1.0, 1.5)
    assert d2_mask(5, 10) == (1.5, 1.5, 1.5)
    assert d2_mask(8, 10) == (1.5, 1.0, 1.0)


def test_unobserved_equals_observed_for_ar():
    ex = Exact(AR, COARSE)
    assert abs(ex.truth_new_only_observes(0.6)) < 1e-15
