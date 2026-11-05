"""Phase 6-5..6-7: frozen model, alert engine guards and the one-time OOS evaluator.

Synthetic data only (its own sealed period); the real final OOS period is never read here.
"""

import ast
import copy
import datetime as dt

import numpy as np
import pytest
from conftest import ROOT
from test_phase5 import ds  # noqa: F401  (synthetic dataset fixture)

from soxl_alert.alerting import freeze as F
from soxl_alert.alerting.engine import OOSSealed, run_alert
from soxl_alert.config import load_config
from soxl_alert.optimize import calibration as C


@pytest.fixture(scope="module")
def cfg():
    c = copy.deepcopy(load_config())
    c["phase5"]["targets"] = {"T7": ["bv", 3, "any"]}
    c["phase5"]["optuna"]["trials"] = 3
    c["phase5"]["optuna"]["startup_trials"] = 2
    c["phase5"]["optuna"]["families"] = ["logreg"]
    c["phase6"]["freeze"]["inner_years"] = [2013, 2014, 2015]
    c["phase6"]["bootstrap_reps"] = 50
    c["research"]["oos_evaluated"] = False
    return c


@pytest.fixture(scope="module")
def frozen(cfg, ds, tmp_path_factory):  # noqa: F811
    root = tmp_path_factory.mktemp("root")
    out = root / "experiments" / "phase6" / "F6-test"
    out.mkdir(parents=True)
    card = F.freeze(root, cfg, ds, out, log=lambda m: None)
    return root, card


def test_freeze_is_deterministic_and_development_only(cfg, ds, frozen, tmp_path):  # noqa: F811
    root, card = frozen
    out = tmp_path / "experiments" / "phase6" / "F6-again"
    out.mkdir(parents=True)
    again = F.freeze(tmp_path, cfg, ds, out, log=lambda m: None)
    for k in ("spec", "thresholds", "calibration", "fingerprint", "baselines", "features"):
        assert again[k] == card[k], k
    assert card["training"]["last_label_end"] < str(ds.periods.final_oos_start)
    assert card["reference"]["last"] <= "2015-12-31" and card["reference"]["first"] >= "2013"
    t = card["thresholds"]["model"]
    assert t["high_alert"] >= t["warning"] >= t["watch"]
    model, ok, _ = F.rebuild(card, ds, cfg)
    assert ok


def test_calibration_parameters_reproduce_the_calibrator():
    rng = np.random.default_rng(3)
    p = rng.random(400)
    y = (rng.random(400) < p**2).astype(int)
    q = rng.random(50)
    for m in ("platt", "isotonic", "none"):
        c = C.Calibrator(m).fit(p, y)
        assert np.allclose(F.apply_calibration(F.calibrator_params(c), q), c.transform(q))


def test_engine_refuses_sealed_dates(cfg, ds, frozen):  # noqa: F811
    root, _ = frozen
    with pytest.raises(OOSSealed):
        run_alert(root, cfg, ds, dt.date(2016, 6, 1))


def test_final_token_only_in_periods_and_the_final_evaluator():
    allowed = {ROOT / "src/soxl_alert/research/periods.py", ROOT / "src/soxl_alert/final/oos.py"}
    for path in (ROOT / "src" / "soxl_alert").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        names |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        if "FINAL_EVALUATION_TOKEN" in names or "final_oos_rows" in names:
            assert path in allowed, path


def test_config_records_the_phase6_decisions():
    p6 = load_config()["phase6"]
    assert p6["r_star"] == 0.15 and p6["evaluate"] == ["T7"]
    assert p6["alert_baselines"]["volrank_high"]["status"] == "pre-registered"
    assert p6["alert_baselines"]["volrank_low"]["status"] == "post-hoc"
