"""Hand-computed values, boundary conditions and FAILED handling (fixed synthetic arrays)."""

import math

import numpy as np
import pytest
from scipy.stats import t as student_t

from experiments.phase8c.sim_main import criteria, methods
from experiments.phase8c.sim_main.common import ALPHAS, rng

K9 = [
    "DM_NWauto",
    "DM_NW5",
    "DM_NW10",
    "DM_NW20",
    "DM_NW40",
    "MBB_L10",
    "MBB_L20",
    "MBB_L40",
    "MBB_L60",
    "SB_L20",
    "SB_L40",
]


def test_hac_hand_values():
    d = np.array([[1.0, 0.0, 2.0, 1.0, 3.0, 2.0, 4.0, 3.0]])
    # mean 2; deviations -1,-2,0,-1,1,0,2,1; gamma0 = 12/8 = 1.5
    dev = d[0] - 2.0
    g = [sum(dev[t] * dev[t - k] for t in range(k, 8)) / 8 for k in range(6)]
    assert g[0] == 1.5
    lrv = g[0] + 2 * sum((1 - k / 6) * g[k] for k in range(1, 6))
    c_n = math.sqrt((8 + 1 - 6 + 6 / 8) / 8)  # = sqrt(0.46875)
    assert math.isclose(c_n, 0.6846531968814576)
    lo, hi, failed = methods.hac_batch(d, ["DM_NW5"])["DM_NW5"]
    if lrv > 0:
        se = math.sqrt(lrv / 8) / c_n
        for i, a in enumerate(ALPHAS):
            q = student_t.ppf(1 - a, 7)
            assert math.isclose(lo[0, i], 2.0 - q * se) and math.isclose(hi[0, i], 2.0 + q * se)
        assert not failed[0]
    else:
        assert failed[0]


def test_auto_lag():
    assert methods.lag_of("DM_NWauto", 504) == 5 and methods.lag_of("DM_NWauto", 2016) == 7


def test_constant_d_hac_failed_bootstrap_equal_mean():
    d = np.full((1, 64), 0.25)
    lo, hi, failed = methods.run_methods(d, K9, 49, [123])
    for j, m in enumerate(K9):
        if m.startswith("DM_"):
            assert failed[0, j]
        else:
            assert not failed[0, j] and np.allclose(lo[0, j], 0.25) and np.allclose(hi[0, j], 0.25)


def test_nonfinite_d_fails_every_method():
    d = np.zeros((2, 64))
    d[1, 5] = np.nan
    d[0] = np.linspace(-1, 1, 64)
    lo, hi, failed = methods.run_methods(d, K9, 49, [1, 2])
    assert failed[1].all() and np.isnan(lo[1]).all()
    assert not failed[0, K9.index("MBB_L10")]


def test_mbb_full_block_and_quantile_type7():
    x = np.arange(10, dtype=float)
    assert np.allclose(methods.mbb_means(x, 10, 5, rng(1)), 4.5)
    assert criteria.type7_quantile([1, 2, 3, 4], 0.25) == 1.75


def test_sb_matches_pilot_kernel():
    from experiments.phase8c.pilot import kernels as pk

    x = np.random.default_rng(5).standard_normal(300)
    a = methods.sb_means(x, 20, 400, rng(77))
    b = pk.sb_means(x, 20, 400, rng(77))
    assert np.array_equal(a, b)


def test_bootstrap_deterministic_per_seed():
    x = np.random.default_rng(6).standard_normal(100)
    r1 = methods.bootstrap_bounds(x, "SB_L20", 99, 42)
    r2 = methods.bootstrap_bounds(x, "SB_L20", 99, 42)
    assert np.array_equal(r1[0], r2[0]) and np.array_equal(r1[1], r2[1])


def test_validity_errors():
    with pytest.raises(ValueError):
        methods.bootstrap_bounds(np.zeros(30), "MBB_L40", 9, 1)


def test_decisions_and_formats():
    assert criteria.a_binary(0.0001, 0.0) and not criteria.a_binary(0.0, 0.0)
    assert criteria.b_three_way(0.01, 0.02, 0.0) == "PASS"
    assert criteria.b_three_way(-0.02, 0.0, 0.0) == "FAIL"
    assert criteria.b_three_way(-0.01, 0.01, 0.0) == "INCONCLUSIVE"


def _cells(rates, reps=1000, failed=0):
    return [
        {"cell_id": f"c{i}", "pass": int(r * reps) - failed, "failed": failed, "reps": reps}
        for i, r in enumerate(rates)
    ]


def test_size_criterion_hand_limit():
    lim = criteria.cell_size_limit(0.05, 0.01, 0.05, 100, 1000)
    assert math.isclose(lim, 0.06 + 3.290526731491926 * math.sqrt(0.06 * 0.94 / 1000))
    ok = criteria.size_criterion(_cells([0.05] * 99 + [0.084]), 0.05, 0.01, 0.05)
    assert ok["pass"]
    over = criteria.size_criterion(_cells([0.05] * 99 + [0.086]), 0.05, 0.01, 0.05)
    assert not over["pass"] and not over["per_cell_pass"]
    pooled = criteria.size_criterion(_cells([0.061] * 100), 0.05, 0.01, 0.05)
    assert pooled["per_cell_pass"] and not pooled["pass"]
    # FAILED counts as PASS for size and > 1% FAILED is inadmissible
    f = criteria.size_criterion(_cells([0.05] * 100, failed=11), 0.05, 0.01, 0.05)
    assert not f["pass"] and len(f["failed_share_over_1pct"]) == 100
    assert criteria.size_rate(40, 10, 1000) == 0.05 and criteria.power_rate(40, 1000) == 0.04


def test_wilson_and_v_limit_hand():
    # z = 1.644854: centre 0.8 + z^2/2000 = 0.801353, half 0.020850, den 1.002706 -> 0.77840
    assert abs(criteria.wilson_lower(0.8, 1000, 0.95) - 0.77840) < 1e-5
    assert abs(criteria.v_power_limit(0.8, 1000) - (0.8 - 1.645 * 0.4 / math.sqrt(1000))) < 1e-15
    assert criteria.v_status(True, 0.78, 0.8, 1000) == "CONFIRMED"
    assert criteria.v_status(True, 0.77, 0.8, 1000) == "TARGET_NOT_CONFIRMED"
    assert criteria.v_status(False, 0.95, 0.8, 1000) == "SIZE_NOT_CONFIRMED"


def test_size_adjusted_threshold_failed_as_inf():
    v = np.array([0.1, 0.2, np.nan, 0.4, 0.5])
    # with nan -> +inf: sorted 0.1, 0.2, 0.4, 0.5, inf; type-7 0.5 quantile = 0.4
    assert criteria.type7_quantile(np.where(np.isfinite(v), v, np.inf), 0.5) == 0.4
    assert criteria.size_adjusted_threshold(np.array([0.0, 1.0, 2.0, 3.0, 4.0]), 0.25) == 3.0


def test_selection_tie_family_and_fallbacks():
    power = {"DM_NW5": 0.79, "MBB_L20": 0.80, "SB_L20": 0.70, "DM_NW10": 0.60}
    s = criteria.select(["MBB_L20", "DM_NW5", "SB_L20"], power, K9, 300)
    assert math.isclose(criteria.tie_threshold(0.8, 300), math.sqrt(0.32 / 300))
    assert s["primary"] == "DM_NW5" and s["sensitivity"] == "MBB_L20"
    s2 = criteria.select(["MBB_L20", "SB_L20"], power, K9, 300)
    assert s2["primary"] == "MBB_L20" and s2["sensitivity"] == "SB_L20"
    s3 = criteria.select(["SB_L20"], power, K9, 300)
    assert s3["status"] == "NO_SENSITIVITY_METHOD"
    assert criteria.select([], power, K9, 300)["status"] == "NO_METHOD"


def test_choose_length():
    per = {
        504: {"size_pass": True, "median_wilson": 0.7},
        756: {"size_pass": False, "median_wilson": 0.9},
        1008: {"size_pass": True, "median_wilson": 0.81},
    }
    assert criteria.choose_length(per, 0.8) == 1008
    assert criteria.choose_length({504: per[504]}, 0.8) is None


def test_selection_boundary_powers():
    # power exactly 1.0: threshold 0, the leader alone; earliest K9 among equal leaders
    s = criteria.select(["MBB_L20", "DM_NW5"], {"DM_NW5": 1.0, "MBB_L20": 0.9}, K9, 300)
    assert s["primary"] == "DM_NW5" and s["sensitivity"] == "MBB_L20" and s["ties"] == ["DM_NW5"]
    both = {"DM_NW5": 1.0, "DM_NW10": 1.0, "MBB_L20": 1.0}
    s = criteria.select(list(both), both, K9, 300)
    assert s["primary"] == "DM_NW5" and s["sensitivity"] == "MBB_L20"
    # power exactly 0.0 everywhere
    zero = {"SB_L20": 0.0, "MBB_L10": 0.0, "DM_NW40": 0.0}
    s = criteria.select(list(zero), zero, K9, 300)
    assert s["primary"] == "DM_NW40" and s["sensitivity"] == "MBB_L10"
    # all equal and interior: every method tied, earliest in K9 order wins
    eq = {m: 0.5 for m in ("SB_L40", "MBB_L60", "DM_NW20")}
    s = criteria.select(list(eq), eq, K9, 300)
    assert s["primary"] == "DM_NW20" and s["ties"] == ["DM_NW20", "MBB_L60", "SB_L40"]
    assert s["sensitivity"] == "MBB_L60"
    # sensitivity side at 1.0 and 0.0
    p = {"DM_NW5": 0.9, "MBB_L20": 1.0, "SB_L20": 1.0}
    s = criteria.select(["DM_NW5", "MBB_L20", "SB_L20"], p, K9, 300)
    assert s["primary"] == "MBB_L20" and s["sensitivity"] == "DM_NW5"
    p = {"DM_NW5": 0.0, "DM_NW10": 0.0, "MBB_L20": 0.7}
    s = criteria.select(list(p), p, K9, 300)
    assert s["primary"] == "MBB_L20" and s["sensitivity"] == "DM_NW5"
    # same-family fallback with the remaining methods at 1.0
    p = {"SB_L20": 1.0, "SB_L40": 1.0, "MBB_L10": 1.0}
    s = criteria.select(list(p), p, K9, 300)
    assert s["primary"] == "MBB_L10" and s["sensitivity"] == "SB_L20"
