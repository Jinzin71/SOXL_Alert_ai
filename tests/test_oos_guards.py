"""One-time final-OOS guards and data sealing.

Evaluator tests use SYNTHETIC data with their own sealed period, in a temporary git repository; the
real final OOS is never read. Real-store tests only check that sealed loading returns no row on or
after the OOS start (files of later years are not opened).
"""

import copy
import datetime as dt
import json
import subprocess
import sys

import pandas as pd
import pytest
from conftest import ROOT
from test_phase5 import ds  # noqa: F401  (synthetic dataset fixture)

from soxl_alert.alerting import freeze as F
from soxl_alert.config import load_config
from soxl_alert.final import oos as O
from soxl_alert.research.periods import SealedPeriodError, final_oos_rows, seal_cutoff


def git(root, *cmd):
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *cmd],
        cwd=root,
        check=True,
        capture_output=True,
    )


def commit_all(root, msg="x"):
    git(root, "add", "-A")
    git(root, "commit", "-qm", msg)


@pytest.fixture(scope="module")
def cfg():
    c = copy.deepcopy(load_config())
    c["phase5"]["targets"] = {"T7": ["bv", 3, "any"]}
    c["phase5"]["optuna"].update(trials=3, startup_trials=2, families=["logreg"])
    c["phase6"]["freeze"]["inner_years"] = [2013, 2014, 2015]
    c["phase6"]["bootstrap_reps"] = 30
    c["research"]["oos_evaluated"] = False
    return c


@pytest.fixture(scope="module")
def card_template(cfg, ds, tmp_path_factory):  # noqa: F811
    root = tmp_path_factory.mktemp("cardroot")
    out = root / "experiments" / "phase6" / "F6-t"
    out.mkdir(parents=True)
    return F.freeze(root, cfg, ds, out, log=lambda m: None)


@pytest.fixture
def repo(tmp_path, cfg, ds, card_template, monkeypatch):  # noqa: F811
    """A git repository holding a frozen card, the protocols, and an active registration."""
    root = tmp_path / "repo"
    card_dir = root / "models" / "registry" / card_template["model_id"]
    card_dir.mkdir(parents=True)
    (card_dir / "card.json").write_text(json.dumps(card_template), encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "oos_protocol.md").write_text("protocol\n")
    (root / "docs" / "prospective_protocol.md").write_text("prospective\n")
    t = ds.labels["bv__h3__up"].notna() & ds.labels["bv__h3__down"].notna()
    oos_rows = ds.labels.index[t & (ds.labels.index >= pd.Timestamp(ds.periods.final_oos_start))]
    extent = {
        "first_row": str(oos_rows.min().date()),
        "last_label_row": str(oos_rows.max().date()),
        "boundary_missing_sessions": [],
    }
    monkeypatch.setattr(O, "oos_extent", lambda root, cfg: extent)
    git(root, "init", "-q")
    commit_all(root, "init")
    reg = json.loads(O.register(root, cfg, card_dir / "card.json", "test").read_text())
    assert "approval_phrase" not in reg and reg["approval"]["issued"] is False
    commit_all(root, "register")
    reg["approval_phrase"] = O.issue_approval(root, cfg)  # synthetic phrase, temp repo only
    commit_all(root, "issue approval")
    calls = []

    def factory():
        calls.append(1)
        return ds

    return root, reg, factory, calls


def test_wrong_phrase_is_refused_before_any_data_is_loaded(repo, cfg):
    root, reg, factory, calls = repo
    with pytest.raises(O.EvaluationRefused, match="approval"):
        O.evaluate(root, cfg, "APPROVED-OOS-000000000000", factory)
    assert calls == [] and not (root / "experiments" / "oos" / "LOCK").exists()


def test_hash_mismatch_and_dirty_tree_are_refused(repo, cfg):
    root, reg, factory, calls = repo
    (root / "stray.txt").write_text("x")
    with pytest.raises(O.EvaluationRefused, match="not clean"):
        O.evaluate(root, cfg, reg["approval_phrase"], factory)
    (root / "stray.txt").unlink()
    (root / "docs" / "prospective_protocol.md").write_text("changed\n")
    commit_all(root, "edit protocol")
    with pytest.raises(O.EvaluationRefused, match="changed"):
        O.evaluate(root, cfg, reg["approval_phrase"], factory)
    assert calls == []


def test_one_run_with_committed_lock_and_result_fields(repo, cfg):
    root, reg, factory, calls = repo
    res = json.loads(O.evaluate(root, cfg, reg["approval_phrase"], factory).read_text())
    assert calls == [1]
    log = subprocess.run(
        ["git", "log", "--format=%s"], cwd=root, capture_output=True, text=True
    ).stdout
    assert f"OOS evaluation lock {reg['registration_id']}" in log
    assert res["operational_approval"] == "NOT_GRANTED"
    assert res["model_type"] == "DIRECTIONLESS_LARGE_MOVE_ALERT"
    assert res["evidence_scope"] == "SINGLE_HISTORICAL_MARKET_PATH"
    assert res["final_verdict"] in ("PASS", "FAIL", "INCONCLUSIVE")
    assert "NOT approval for live operation" in res["disclaimer"]
    assert res["oos_start"] and res["oos_end"] and "NOT STARTED" in res["prospective_validation"]
    assert "insufficient" in res["sample"]
    # every soxl_alert module the evaluation loaded is covered by the registered code hashes
    loaded = {
        m.__file__
        for n, m in sys.modules.items()
        if n.startswith("soxl_alert") and getattr(m, "__file__", None)
    }
    covered = {str(O.PKG.parent / k) for k in reg["hashes"]["code"]}
    assert loaded <= covered


def test_rerun_refused_after_lock_or_result_deletion(repo, cfg):
    root, reg, factory, _ = repo
    O.evaluate(root, cfg, reg["approval_phrase"], factory)
    commit_all(root, "result")
    git(root, "rm", "-q", "experiments/oos/LOCK", "experiments/oos/result.json")
    git(root, "commit", "-qm", "try to undo")
    with pytest.raises(O.EvaluationRefused, match="history"):
        O.evaluate(root, cfg, reg["approval_phrase"], factory)
    with pytest.raises(O.EvaluationRefused, match="history"):
        O.register(root, cfg, root / reg["card_path"], "again")


def test_failure_after_lock_blocks_rerun_even_if_lock_file_is_deleted(repo, cfg):
    root, reg, _, _ = repo

    def broken():
        raise RuntimeError("crash while loading")

    with pytest.raises(RuntimeError):
        O.evaluate(root, cfg, reg["approval_phrase"], broken)
    (root / "experiments" / "oos" / "LOCK").unlink()
    with pytest.raises(O.EvaluationRefused, match="history"):
        O.evaluate(root, cfg, reg["approval_phrase"], lambda: None)


def test_reregistration_keeps_the_old_one_as_superseded(repo, cfg):
    root, reg, _, _ = repo
    new = json.loads(O.register(root, cfg, root / reg["card_path"], "again").read_text())
    old = json.loads((root / "experiments/oos/registration_superseded_1.json").read_text())
    assert old["status"] == "superseded" and old["registration_id"] == reg["registration_id"]
    assert new["registration_id"] != reg["registration_id"] and new["status"] == "active"
    commit_all(root, "re-register")
    with pytest.raises(O.EvaluationRefused, match="no approval phrase"):
        O.evaluate(root, cfg, reg["approval_phrase"], lambda: None)  # old phrase is dead
    phrase = O.issue_approval(root, cfg)
    commit_all(root, "issue")
    with pytest.raises(O.EvaluationRefused, match="already issued"):
        O.issue_approval(root, cfg)
    with pytest.raises(O.EvaluationRefused, match="approval"):
        O.evaluate(root, cfg, reg["approval_phrase"], lambda: None)
    assert phrase != reg["approval_phrase"]


def test_unauthorized_access_to_sealed_rows_is_refused(cfg, ds):  # noqa: F811
    with pytest.raises(SealedPeriodError):
        seal_cutoff(cfg, "not-the-token")
    assert seal_cutoff(cfg) == pd.Timestamp(str(cfg["research"]["final_oos_start"]))
    with pytest.raises(SealedPeriodError):
        final_oos_rows(ds.labels, ds.periods, "guess")
    from soxl_alert.features.dataset import build_dataset

    with pytest.raises(SealedPeriodError):
        build_dataset(cfg, ROOT, oos_access="guess")


def test_verdict_and_sample_rules():
    assert O.verdict({"a": "PASS", "b": "PASS"}) == "PASS"
    assert O.verdict({"a": "PASS", "b": "INSUFFICIENT_SAMPLE"}) == "INCONCLUSIVE"
    assert O.verdict({"a": "FAIL", "b": "INSUFFICIENT_SAMPLE"}) == "FAIL"
    assert O.sample_status(19, 252, 20, 200) == "INSUFFICIENT_SAMPLE"
    assert O.sample_status(20, 199, 20, 200) == "INSUFFICIENT_SAMPLE"
    assert O.sample_status(20, 200, 20, 200) == "OK"
    rules = load_config()["phase6"]["oos_sample_rules"]
    assert (rules["overall_min_events"], rules["full_years"], rules["partial_year"]) == (
        50,
        [2024, 2025],
        2026,
    )


@pytest.mark.skipif(
    not (ROOT / "data" / "store_manifest.json").exists(), reason="store not available"
)
def test_default_loading_is_sealed_on_the_real_store():
    from soxl_alert.config import PROJECT_ROOT
    from soxl_alert.data.loader import load_source
    from soxl_alert.features.dataset import build_dataset

    cfg = copy.deepcopy(load_config())
    cfg["research"]["oos_evaluated"] = False  # the seal as it applies before an evaluation
    start = pd.Timestamp(str(cfg["research"]["final_oos_start"]))
    for sid in [cfg["features"]["primary"], *cfg["features"]["auxiliary"].values()]:
        f = load_source(PROJECT_ROOT / cfg["data"]["manifest"], sid, PROJECT_ROOT, cfg=cfg).frame
        assert f.index.max() < start
    d = build_dataset(cfg)
    assert d.sealed_before == start
    assert d.features.index.max() < start and d.labels.index.max() < start
    assert dt.date.fromisoformat(str(cfg["research"]["final_oos_start"])) == dt.date(2024, 1, 2)
