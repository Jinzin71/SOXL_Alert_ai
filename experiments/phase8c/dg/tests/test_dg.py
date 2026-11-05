"""SIM-DG-1 tests: small synthetic inputs only, test seed namespace, no values printed."""

import math

import numpy as np
import pytest

from experiments.phase8c.dg import forbidden_check, schema
from experiments.phase8c.dg import kernels as K
from experiments.phase8c.dg import seeds as SD
from experiments.phase8c.dg import stats as ST
from experiments.phase8c.dg.run_dg import category, chi2_quantile, first_crossing


def test_static_forbidden_check_passes():
    assert forbidden_check.check_package() == []


def test_forbidden_check_detects(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import soxl_alert\nx = 'data/raw/a'\nrng.binomial(1, 0.5)\n", encoding="utf-8")
    assert len(forbidden_check.check_file(bad)) == 3


def test_seed_namespaces():
    s = SD.seed_string("dg1", "P01", namespace="diag")
    assert s.startswith("diag|" + SD.SPEC_SHA256 + "|")
    t = SD.seed_string("dg1", "P01", namespace="diag_timing")
    assert t.startswith("diag_timing|") and s != t
    with pytest.raises(ValueError):
        SD.seed_string("x", namespace="other")
    a = SD.rng_for("x", namespace="diag_test").standard_normal(3)
    b = SD.rng_for("x", namespace="diag_test").standard_normal(3)
    assert np.array_equal(a, b)


def test_category_edges():
    assert category(2.0**20 * 1e-10, 1e-5) == "2^20"
    assert category(2.0**20 * 1e-10 * 1.01, 1e-5) == "2^21"
    assert category(2.0**30 * 1e-10, 1e-5) == ">2^26"
    assert category(1e-30, 1e-5) == "2^20"


def test_chi2_quantile_reasonable():
    assert 130 < chi2_quantile(0.99, 100) < 140


def test_first_crossing():
    assert first_crossing([0.0, 0.0005, 0.0015, 0.003], 0.001) == 2
    assert first_crossing([0.0, 0.0001], 0.001) is None


def test_schema_rejects_raw_values():
    good = {"dg1": {"P01|shared": {"n_category_by_s": {"4e-5": "2^21"}, "units_total": 20}}}
    assert schema.check(good) == []
    assert schema.check({"dg1": {"x": {"mean_g": 0.0012}}})
    assert schema.check({"dg1": {"x": {"lrv": "0.0012"}}})
    assert schema.check({"dg1": {"x": {"tau": 412}}})


def test_iact_and_batch_on_synthetic_ar1():
    rng = SD.rng_for("ar1", namespace="diag_test")
    rho = 0.9
    n = 2**17
    x = np.empty(n)
    e = rng.standard_normal(n)
    x[0] = e[0] / math.sqrt(1 - rho * rho)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + e[i]
    tau = ST.iact_geyer(x)
    assert 0.7 * 19.0 < tau < 1.3 * 19.0
    w = SD.rng_for("white", namespace="diag_test").standard_normal(n)
    se, nb = ST.batch_se(w, 256)
    assert nb == n // 256 and 0.8 / math.sqrt(n) < se < 1.25 / math.sqrt(n)
    assert ST.iact_geyer(np.ones(10)) is None


def test_distortion_neutral_and_direction():
    p = np.linspace(0.01, 0.6, 50)
    for f, neutral in (("F1", 1.0), ("F2", 1.0), ("F3", 1.0), ("F4", 1.0)):
        assert np.allclose(K.distort(p, f, neutral, 0.13), p)
    assert np.all(K.distort(p, "F1", 2.0, 0.13) > p)
    assert np.all(K.distort(p, "F2", 0.5, 0.13) < p)


def test_regime_share_and_event_prob_shape():
    procs = K.load_processes()
    proc = procs["P09_rs_persistent"]
    z, r = K.gen_latent(SD.rng_for("rs", namespace="diag_test"), 2**18, proc)
    assert z.shape == r.shape and set(np.unique(r)) <= {0, 1}
    assert 0.15 < r.mean() < 0.35
    q = K.q_values(z, r, 0.05, proc)
    pi = K.event_prob(q)
    assert pi.size == z.size - 3 and np.all((pi >= 0) & (pi <= 1)) and np.all(q <= 0.5)


def test_predictor_monotone_and_calibrated_small():
    procs = K.load_processes()
    proc = procs["P01_center"]
    a = 0.05
    pred = K.Predictor(proc, a)
    xs = np.linspace(-4, 4, 200)
    pv = pred(xs, np.zeros(200, dtype=np.int8))
    assert np.all(np.diff(pv) > 0) and np.all((pv > 0) & (pv < 1))
    pi, pn, pc = K.build_base(
        SD.rng_for("cal", namespace="diag_test"), 2**17, proc, a, pred, "different"
    )
    assert abs(pn.mean() - pi.mean()) < 0.01 and abs(pc.mean() - pi.mean()) < 0.01
    pi2, pn2, pc2 = K.build_base(
        SD.rng_for("cal2", namespace="diag_test"), 2**12, proc, a, pred, "shared"
    )
    assert np.array_equal(pn2, pc2)


def test_truth_terms_exchangeable_shared_zero():
    pi = np.array([0.1, 0.2])
    p = np.array([0.12, 0.18])
    assert np.all(K.truth_terms(p, p, pi) == 0.0)


def test_window_shift():
    s = K.window_shift(10, 4)
    assert list(s) == [1.0, 1.0, 1.5, 1.5, 1.0, 1.0, 1.5, 1.5, 1.0, 1.0]
