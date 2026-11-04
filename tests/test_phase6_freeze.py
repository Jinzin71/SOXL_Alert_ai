"""Phase 6-5..6-7: frozen model, alert engine guards and the one-time OOS evaluator.

Synthetic data only (its own sealed period); the real final OOS period is never read here.
"""

import ast
import copy
import datetime as dt
import json

import numpy as np
import pytest
from conftest import ROOT
from test_phase5 import ds  # noqa: F401  (synthetic dataset fixture)

from soxl_alert.alerting import freeze as F
from soxl_alert.alerting.engine import OOSSealed, run_alert
from soxl_alert.config import load_config
from soxl_alert.final import oos as O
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


def _register(root, cfg, card):
    doc = root / "docs" / "oos_protocol.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text("protocol\n")
    card_path = root / "models" / "registry" / card["model_id"] / "card.json"
    return json.loads(O.register(root, cfg, card_path, doc, "test").read_text())


def test_oos_evaluator_runs_once_and_refuses_changes(cfg, ds, frozen):  # noqa: F811
    root, card = frozen
    reg = _register(root, cfg, card)
    with pytest.raises(O.EvaluationRefused, match="approval"):
        O.evaluate(root, cfg, ds, "wrong", require_clean_git=False)
    sealed = copy.deepcopy(cfg)
    sealed["research"]["oos_evaluated"] = True
    with pytest.raises(O.EvaluationRefused, match="already"):
        O.evaluate(root, sealed, ds, reg["approval_phrase"], require_clean_git=False)
    changed = copy.deepcopy(cfg)
    changed["phase6"]["r_star"] = 0.10
    with pytest.raises(O.EvaluationRefused, match="changed"):
        O.evaluate(root, changed, ds, reg["approval_phrase"], require_clean_git=False)
    out = O.evaluate(root, cfg, ds, reg["approval_phrase"], require_clean_git=False)
    res = json.loads(out.read_text())
    assert res["status"] == "COMPLETE"
    assert res["rows"]["first"] >= str(ds.periods.final_oos_start)
    assert set(res["criteria"]) == {
        "1_pr_auc_vs_naive",
        "2_brier_skill_and_ece",
        "3_precision_ge_1_5_base",
        "4_lift_gt_1_in_2024_2025",
    }
    assert res["alerts"]["model"]["target_rate"] == cfg["phase6"]["r_star"]
    assert "volrank_low_precision_diff_posthoc" in res["versus_baselines"]
    with pytest.raises(O.EvaluationRefused, match="already"):
        O.evaluate(root, cfg, ds, reg["approval_phrase"], require_clean_git=False)
    with pytest.raises(O.EvaluationRefused, match="already registered"):
        _register(root, cfg, card)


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
