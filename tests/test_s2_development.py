"""S2 development (decision record 22): read limit, firewall dataset access, attempt log,
alert-usefulness metrics, criteria and early stop. Synthetic data and temporary repositories only;
the real repository is read only for the S2 plan and the FIXED criteria hash (no market data)."""

import ast
import copy
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT
from test_study_firewall import ap, commit, make_repo
from test_two_stores import checkout

from soxl_alert.config import load_config
from soxl_alert.data import calendar as cal
from soxl_alert.data.loader import load_source
from soxl_alert.data.store import sync_store
from soxl_alert.develop import attempts as AT
from soxl_alert.develop import run as R
from soxl_alert.develop import wf
from soxl_alert.study import access_log
from soxl_alert.study.context import StudyContext
from soxl_alert.study.errors import StudyRefused

DEVELOP = ROOT / "src" / "soxl_alert" / "develop"


# ----------------------------------------------------------------------------- read limit
@pytest.fixture
def two_stores(tmp_path):
    r = tmp_path / "proj"
    (r / "data").mkdir(parents=True)
    (r / "data" / "manifest.yaml").write_text(
        "sources:\n  soxl_store: {kind: soxl_alert_store, symbol: SOXL}\n"
    )
    dates = cal.sessions(dt.date(2023, 11, 1), dt.date(2024, 2, 15))
    sync_store(checkout(tmp_path / "dev", dates), r, market=["SOXL"], role="dev")
    sync_store(checkout(tmp_path / "new", dates), r, market=["SOXL"], role="oos")
    return r


def unsealed():
    c = copy.deepcopy(load_config())
    c["research"]["oos_evaluated"] = True
    return c


def test_last_bar_limits_both_stores_and_before_the_oos_start_reads_dev_only(two_stores):
    m = two_stores / "data" / "manifest.yaml"
    f = load_source(m, "soxl_store", two_stores, cfg=unsealed(), last_bar=dt.date(2024, 1, 31))
    assert f.frame.index.max() == pd.Timestamp("2024-01-31")
    assert f.frame.index.min() == pd.Timestamp("2023-11-01")
    g = load_source(m, "soxl_store", two_stores, cfg=unsealed(), last_bar=dt.date(2023, 12, 29))
    assert g.frame.index.max() == pd.Timestamp("2023-12-29") and "oos" not in g.meta.sha256
    h = load_source(m, "soxl_store", two_stores, cfg=unsealed())
    assert h.frame.index.max() == pd.Timestamp("2024-02-15")  # unchanged without last_bar


def test_last_bar_also_applies_when_sealed(two_stores):
    c = copy.deepcopy(load_config())
    c["research"]["oos_evaluated"] = False
    m = two_stores / "data" / "manifest.yaml"
    f = load_source(m, "soxl_store", two_stores, cfg=c, last_bar=dt.date(2023, 12, 1))
    assert f.frame.index.max() == pd.Timestamp("2023-12-01")


# ----------------------------------------------------------------------------- firewall
def test_development_dataset_needs_f_and_stops_at_the_unblock(tmp_path, monkeypatch):
    import soxl_alert.features.dataset as D

    calls = []

    class Fake:
        features = pd.DataFrame(index=pd.bdate_range("2019-01-02", "2019-06-28"))
        sources = {"soxl": {"sha256": "x"}}

    monkeypatch.setattr(
        D, "build_dataset", lambda cfg, root, last_bar=None: calls.append(last_bar) or Fake()
    )
    root = make_repo(tmp_path, [ap("B")], unblock=True)
    access_log.append(root, "TST", "development_unblock_recorded")
    commit(root, "log")
    ctx = StudyContext(root, "TST")
    with pytest.raises(StudyRefused, match="approval item F"):
        ctx.development_dataset({}, dt.date(2019, 6, 28))
    assert calls == []
    root2 = make_repo(tmp_path / "b", [ap("B"), ap("F")], unblock=True)
    access_log.append(root2, "TST", "development_unblock_recorded")
    commit(root2, "log")
    ctx2 = StudyContext(root2, "TST")
    with pytest.raises(StudyRefused, match="past it"):
        ctx2.development_dataset({}, dt.date(2020, 1, 2))
    ds = ctx2.development_dataset({}, dt.date(2019, 6, 28))
    assert ds is not None and calls == [dt.date(2019, 6, 28)]
    last = json.loads(access_log.log_path(root2, "TST").read_text().splitlines()[-1])
    assert last["action"] == "development_dataset" and last["details"]["last_bar"] == "2019-06-28"


def test_develop_package_has_no_direct_data_paths():
    for path in DEVELOP.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        names |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        forbidden = {
            "load_source",
            "build_dataset",
            "read_csv",
            "final_oos_rows",
            "FINAL_EVALUATION_TOKEN",
            "load_store_market",
            "load_store_macro",
        }
        assert not forbidden & names, (path, forbidden & names)


# ----------------------------------------------------------------------------- attempt log
def repo_with_log(tmp_path):
    root = tmp_path / "r"
    (root / "experiments" / "S2").mkdir(parents=True)
    (root / AT.REL).write_text("")
    return root


def test_attempt_log_order_and_tamper_detection(tmp_path):
    root = repo_with_log(tmp_path)
    AT.append(root, {"n": 1, "phase": "declared", "config": {}})
    with pytest.raises(StudyRefused, match="before attempt 1 has a result"):
        AT.append(root, {"n": 2, "phase": "declared"})
        AT.status(root)
    root = repo_with_log(tmp_path / "b")
    AT.append(root, {"n": 1, "phase": "declared"})
    AT.append(root, {"n": 1, "phase": "result", "status": "COMPLETE"})
    assert AT.verify(root, use_git=False) == 2 and AT.status(root)[1]["result"]["status"]
    ls = (root / AT.REL).read_text().splitlines()
    ls[0] = ls[0].replace('"declared"', '"declared", "x": 1')  # an edited earlier line
    (root / AT.REL).write_text("\n".join(ls) + "\n")
    with pytest.raises(StudyRefused, match="broken"):
        AT.verify(root, use_git=False)
    # an edit of the LAST line leaves the chain intact; only the git prefix check catches it


# ----------------------------------------------------------------------------- metrics
def test_metrics_by_hand():
    y = np.array([0, 1, 1, 0, 0, 1, 0, 0, 0, 0])
    a = np.array([1, 1, 0, 0, 0, 0, 1, 0, 0, 0], bool)
    m = wf.metrics(y, a)
    assert (m["hits"], m["alert_days"], m["events"]) == (1, 3, 3)
    assert m["precision"] == pytest.approx(1 / 3) and m["recall"] == pytest.approx(1 / 3)
    assert m["false_alarms_per_year"] == pytest.approx(2 * 252 / 10)
    assert m["alert_rate"] == pytest.approx(0.3)


def test_lead_time_by_hand():
    # clusters: [1, 2] (first touch 2 sessions after day 1) and [5] (touch 1 session after day 5)
    y = np.array([0, 1, 1, 0, 0, 1, 0])
    lead = np.array([np.nan, 2, 1, np.nan, np.nan, 1, np.nan])
    a = np.array([0, 1, 0, 0, 0, 0, 0], bool)
    s = wf.lead_stats(y, a, lead, np.zeros(7))
    assert s["clusters"] == 2 and s["detected"] == 1
    assert s["lead_median"] == 2.0 and s["lead_ge_1_share"] == 1.0
    a2 = np.array([0, 0, 1, 0, 0, 0, 0], bool)  # alert on the second cluster day: 1 session late
    assert wf.lead_stats(y, a2, lead, np.zeros(7))["lead_median"] == 1.0


def test_judge_criteria_and_gate():
    base = {"events": 60, "alert_days": 40, "base_rate": 0.12, "alert_rate": 0.15}
    rv, t7 = {"precision": 0.17}, {"precision": 0.20}
    ok = wf.judge(base | {"precision": 0.18}, rv, t7)
    assert ok["verdict"] == "PASS"
    assert wf.judge(base | {"precision": 0.169}, rv, t7)["verdict"] == "FAIL"  # below rule_vol
    assert wf.judge(base | {"precision": 0.18}, rv, {"precision": 0.215})["verdict"] == "FAIL"
    assert wf.judge(base | {"precision": 0.18, "alert_rate": 0.21}, rv, t7)["verdict"] == "FAIL"
    assert wf.judge(base | {"precision": 0.5, "events": 49}, rv, t7)["verdict"] == (
        "INSUFFICIENT_SAMPLE"
    )
    assert wf.judge(base | {"precision": 0.5, "alert_days": 29}, rv, t7)["verdict"] == (
        "INSUFFICIENT_SAMPLE"
    )


def test_deff_and_acf_within_groups():
    x = np.array([1, 1, 0, 0, 1, 1, 0, 0], float)
    g = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    rho = wf.acf(x, g, 2)
    # lag-1 pairs within groups: (1,1),(1,0),(0,0) twice; products .25,-.25,.25 / var .25
    assert rho[0] == pytest.approx(1 / 3)
    assert wf.deff(np.array([0.5, 0.2, -0.1, 0.3]))["truncated"] == pytest.approx(2.4)


def test_restricted_trial_only_searches_allowed_groups():
    import optuna

    asked = []

    def obj(trial):
        t = wf._Restricted(trial, ["volatility"])
        for g in ("bands", "volatility"):
            if t.suggest_categorical(f"use_{g}", [True, False]):
                asked.append(g)
        return 0.0

    optuna.create_study().optimize(obj, n_trials=5)
    assert set(asked) <= {"volatility"}


# ----------------------------------------------------------------------------- plan and budget
def test_plan_hash_and_config_validation():
    p = R.plan(ROOT)
    assert p["budget"]["max_attempts"] == 12 and p["success_criteria"]["status"] == "FIXED"
    good = {
        "label": ["barrier_vol", 3, "any"],
        "families": ["logreg"],
        "groups": ["volatility"],
        "objective": "inner_precision",
        "stability_penalty": 0.5,
        "trials": 40,
        "startup_trials": 10,
        "calibration_methods": ["none"],
        "r_star": 0.15,
        "seed": 1,
    }
    R.validate_config(good, p)
    for bad in (
        {"trials": 41},
        {"r_star": 0.2},
        {"label": ["close_fixed", 1, "up"]},
        {"families": ["svm"]},
        {"calibration_methods": ["beta"]},
    ):
        with pytest.raises(StudyRefused):
            R.validate_config(good | bad, p)


def test_early_stop_after_three_attempts_without_improvement(tmp_path, monkeypatch):
    root = repo_with_log(tmp_path)

    def add(n, prec, days=100, status="COMPLETE"):
        AT.append(root, {"n": n, "phase": "declared"})
        s = {"precision": prec, "alert_days": days} if status == "COMPLETE" else None
        AT.append(root, {"n": n, "phase": "result", "status": status, "summary": s})

    add(1, 0.20)  # margin 1.645*sqrt(.2*.8/100) = 0.0658
    add(2, 0.30)  # improvement -> best 2
    add(3, 0.31)
    add(4, 0.0, status="FAILED")
    assert R.early_stop_state(root)["streak"] == 2 and not R.early_stop_state(root)["stopped"]
    add(5, 0.33)
    st = R.early_stop_state(root)
    assert st["stopped"] and st["best"][0] == 2


def test_fixed_criteria_file_hash_is_recorded():
    p = R.plan(ROOT)
    sc = p["success_criteria"]
    assert hashlib.sha256((ROOT / sc["file"]).read_bytes()).hexdigest() == sc["sha256"]
    assert "FIXED" in (ROOT / sc["file"]).read_text(encoding="utf-8").splitlines()[2]
    assert Path(ROOT / "experiments/S2/attempts.jsonl").exists()


def test_driver_uses_the_role_names_of_the_plan():
    p = R.plan(ROOT)
    assert {"selection", "quasi_independent"} <= set(p["roles"])
    src = (DEVELOP / "run.py").read_text(encoding="utf-8")
    assert 'load(root, p, "selection")' in src and 'load(root, p, "quasi_independent")' in src
