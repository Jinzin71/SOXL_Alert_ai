"""Phase 8C firewall for follow-up studies (approval D). Synthetic data and temporary git
repositories only; the real repository is read only for the S2 configuration, its approvals and
the T7 record files (no market data)."""

import ast
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path

import pandas as pd
import pytest
import yaml
from conftest import ROOT

from soxl_alert.data import store
from soxl_alert.data.loader import DataSchemaError
from soxl_alert.study import access, access_log, approvals, evaluator, integrity
from soxl_alert.study.config import load_study
from soxl_alert.study.context import StudyContext
from soxl_alert.study.dates import evaluation_window
from soxl_alert.study.errors import EvaluationDataSealed, StudyRefused
from soxl_alert.study.gate import sample_gate

HEADER = "as_of_date,open,high,low,close,volume,close_raw,source,retrieved_at,available_at\n"
ROW = "2020-01-06,10,11,9,10.5,100,10.6,yahoo,2020-01-07T00:00:00+00:00,2020-01-06T21:15:00+00:00\n"


def git(root, *cmd):
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *cmd],
        cwd=root,
        check=True,
        capture_output=True,
    )


def commit(root, msg="x"):
    git(root, "add", "-A")
    git(root, "commit", "-qm", msg)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def make_repo(tmp_path, approvals_list, unblock=False, sample_rule=True):
    """A temporary repository with fake T7 records and a study TST (periods in 2019-2020)."""
    root = tmp_path / "repo"
    (root / "experiments" / "oos").mkdir(parents=True)
    t7 = {
        "final_verdict": "FAIL",
        "operational_recommendation": "withhold adoption",
        "operational_approval": "NOT_GRANTED",
        "registration_id": "REG-test",
    }
    (root / "experiments/oos/result.json").write_text(json.dumps(t7))
    (root / "experiments/oos/LOCK").write_text("{}\n")
    files = ["experiments/oos/result.json", "experiments/oos/LOCK"]
    cfg = {
        "study_id": "TST",
        "t7_reference": {
            "registration_id": "REG-test",
            "result_path": "experiments/oos/result.json",
            "result_fields": t7,
            "files": {f: sha(root / f) for f in files},
        },
        "periods": {
            "old_oos_first_row": "2019-01-02",
            "old_oos_last_outcome_bar": "2019-12-31",
            "new_data_first_bar": "2020-01-02",
            "development": {"approved_unblock": None},
            "evaluation": {"start_rule": "registration_commit_plus_embargo", "embargo_sessions": 5},
        },
        "sample_rule": {"min_rows": 504, "step": 63, "max_rows": 1008, "min_events": 60}
        if sample_rule
        else None,
        "registered_files": [],
    }
    if unblock:
        cfg["periods"]["development"]["approved_unblock"] = {
            "decision": "D1-B",
            "label_outcome_max": "2019-12-31",
        }
    (root / "config" / "studies").mkdir(parents=True)
    (root / "config/studies/TST.yaml").write_text(yaml.safe_dump(cfg))
    (root / "experiments" / "TST").mkdir(parents=True)
    (root / "experiments/TST/approvals.json").write_text(json.dumps({"approvals": approvals_list}))
    git(root, "init", "-q")
    commit(root, "init")
    return root


def ap(item, **kw):
    return {"item": item, "decision": "approved", **kw}


def fake_eval_store(root, sid="TST"):
    d, m = store.role_paths(f"eval:{sid}")
    (root / d / "market" / "SOXL").mkdir(parents=True)
    (root / d / "market/SOXL/2020.csv").write_text(HEADER + ROW)
    rel = "market/SOXL/2020.csv"
    manifest = {
        "store_dir": str(d),
        "source_repository": "x",
        "source_commit": "c",
        "files": {rel: {"sha256": sha(root / d / rel)}},
    }
    (root / m).write_text(json.dumps(manifest))


# ----------------------------------------------------------------------------- G2/G3 sealing
def test_eval_store_is_sealed_outside_the_evaluator(tmp_path):
    root = tmp_path
    (root / "data").mkdir()
    fake_eval_store(root)
    with pytest.raises(EvaluationDataSealed):
        store.load_store_market(root, "SOXL", role="eval:TST")
    with access.granted("evaluator", "OTHER"), pytest.raises(EvaluationDataSealed):
        store.load_store_market(root, "SOXL", role="eval:TST")
    with access.granted("evaluator", "TST"):
        f = store.load_store_market(root, "SOXL", role="eval:TST").frame
    assert list(f.index) == [pd.Timestamp("2020-01-06")]
    with pytest.raises(EvaluationDataSealed):  # access ends with the block
        store.load_store_market(root, "SOXL", role="eval:TST")


def test_dev_and_oos_roles_are_unchanged_and_sync_store_refuses_eval_roles(tmp_path):
    assert store.role_paths("dev") == store.ROLES["dev"]
    assert store.role_paths("oos") == store.ROLES["oos"]
    with pytest.raises(DataSchemaError):
        store.sync_store(tmp_path, tmp_path, role="eval:TST")
    with pytest.raises(DataSchemaError):
        store.role_paths("eval:../x")


def checkout(tmp_path):
    src = tmp_path / "upstream" / "data" / "store"
    (src / "market" / "SOXL").mkdir(parents=True)
    (src / "market/SOXL/2020.csv").write_text(HEADER + ROW)
    (src / "macro").mkdir()
    (src / "macro/vix.csv").write_text("as_of_date,value,source,retrieved_at,available_at\n")
    return tmp_path / "upstream"


def test_eval_store_collection_needs_approval_h_and_committed_registration(tmp_path):
    root = make_repo(tmp_path, [ap("G")])
    up = checkout(tmp_path)
    with pytest.raises(StudyRefused, match="approval item H"):
        store.sync_eval_store(up, root, "TST", market=["SOXL"])
    (root / "experiments/TST/approvals.json").write_text(
        json.dumps({"approvals": [ap("G"), ap("H")]})
    )
    commit(root, "H")
    with pytest.raises(StudyRefused, match="registration"):
        store.sync_eval_store(up, root, "TST", market=["SOXL"])
    evaluator.register(root, "TST")
    commit(root, "register")
    m = store.sync_eval_store(up, root, "TST", market=["SOXL"])
    assert m["role"] == "eval:TST" and (root / store.role_paths("eval:TST")[1]).exists()
    log = access_log.log_path(root, "TST").read_text().splitlines()
    assert json.loads(log[-1])["action"] == "evaluation_store_collected"
    assert "2020-01-06" not in log[-1]  # files are hashed, rows are not parsed or logged


# ----------------------------------------------------------------------------- G1 context
def frame(dates):
    idx = pd.DatetimeIndex(pd.to_datetime(dates), name="date")
    return pd.DataFrame({"x": range(len(idx))}, index=idx)


def test_development_rows_block_old_oos_labels_by_default(tmp_path):
    root = make_repo(tmp_path, [])
    ctx = StudyContext(root, "TST")
    f = frame(["2018-12-24", "2018-12-26", "2018-12-27", "2019-06-03"])
    ends = pd.Series(
        pd.to_datetime(["2018-12-27", "2018-12-31", "2019-01-02", "2019-06-06"]), index=f.index
    )
    assert ctx.development_outcome_max() == dt.date(2018, 12, 31)
    assert list(ctx.development_rows(f, ends).index.strftime("%Y-%m-%d")) == [
        "2018-12-24",
        "2018-12-26",
    ]
    with pytest.raises(EvaluationDataSealed):
        ctx.development_rows(frame(["2018-12-24", "2020-01-02"]), pd.Series(dtype="datetime64[ns]"))


def test_unblock_needs_committed_approval_b_and_a_log_entry(tmp_path):
    root = make_repo(tmp_path, [], unblock=True)
    with pytest.raises(StudyRefused, match="approval item B"):
        StudyContext(root, "TST").development_outcome_max()
    (root / "experiments/TST/approvals.json").write_text(json.dumps({"approvals": [ap("B")]}))
    with pytest.raises(StudyRefused, match="uncommitted"):
        StudyContext(root, "TST").development_outcome_max()
    commit(root, "B")
    with pytest.raises(StudyRefused, match="access log"):
        StudyContext(root, "TST").development_outcome_max()
    access_log.append(root, "TST", "development_unblock_recorded", decision="D1-B")
    assert StudyContext(root, "TST").development_outcome_max() == dt.date(2019, 12, 31)


def test_unblock_cannot_reach_new_data(tmp_path):
    root = make_repo(tmp_path, [], unblock=True)
    cfg = yaml.safe_load((root / "config/studies/TST.yaml").read_text())
    cfg["periods"]["development"]["approved_unblock"]["label_outcome_max"] = "2020-01-02"
    (root / "config/studies/TST.yaml").write_text(yaml.safe_dump(cfg))
    with pytest.raises(StudyRefused):
        load_study(root, "TST")


def test_development_loading_needs_approval_f_before_any_data_is_read(tmp_path, monkeypatch):
    import soxl_alert.data.loader as L

    root = make_repo(tmp_path, [])
    monkeypatch.setattr(L, "load_source", lambda *a, **k: pytest.fail("data was loaded"))
    with pytest.raises(StudyRefused, match="approval item F"):
        StudyContext(root, "TST").load_development("soxl_store")


# ----------------------------------------------------------------------------- G5 access log
def test_access_log_detects_edits_and_removed_committed_lines(tmp_path):
    root = make_repo(tmp_path, [])
    for i in range(3):
        access_log.append(root, "TST", "note", i=i)
    assert access_log.verify(root, "TST") == 3
    commit(root, "log")
    path = access_log.log_path(root, "TST")
    lines = path.read_text().splitlines()
    path.write_text("\n".join([lines[0], lines[2]]) + "\n")
    with pytest.raises(StudyRefused):
        access_log.verify(root, "TST", use_git=False)
    path.write_text("\n".join(lines[:2]) + "\n")  # truncation keeps the chain but loses a line
    assert access_log.verify(root, "TST", use_git=False) == 2
    with pytest.raises(StudyRefused, match="lost committed lines"):
        access_log.verify(root, "TST")


# ----------------------------------------------------------------------------- approval C dates
def test_evaluation_window_follows_the_registration_commit_date_in_new_york():
    def first(ts):
        return evaluation_window(dt.datetime.fromisoformat(ts), 5, dt.date(2026, 11, 4))

    w = first("2026-11-06T15:00:00+00:00")  # Friday 10:00 ET
    assert w["registration_date_et"] == "2026-11-06"
    assert w["embargo_sessions"] == [
        "2026-11-09",
        "2026-11-10",
        "2026-11-11",
        "2026-11-12",
        "2026-11-13",
    ]
    assert w["first_evaluation_row"] == "2026-11-16"
    assert (
        first("2026-11-07T03:30:00+00:00")["first_evaluation_row"] == "2026-11-16"
    )  # 22:30 ET Fri
    late = first("2026-11-06T04:00:00+00:00")  # Thursday 23:00 ET
    assert (
        late["registration_date_et"] == "2026-11-05"
        and late["first_evaluation_row"] == "2026-11-13"
    )
    assert (
        first("2026-11-25T15:00:00+00:00")["embargo_sessions"][0] == "2026-11-27"
    )  # skips Thanksgiving
    with pytest.raises(ValueError):
        evaluation_window(dt.datetime(2026, 11, 6), 5, dt.date(2026, 11, 4))


def test_overlap_check(tmp_path):
    cfg = load_study(make_repo(tmp_path, []), "TST")
    integrity.overlap_check(cfg, dt.date(2020, 1, 10), dt.date(2018, 12, 31))
    for first, dev in (
        (dt.date(2019, 12, 30), dt.date(2018, 12, 31)),
        (dt.date(2020, 1, 10), dt.date(2020, 1, 10)),
    ):
        with pytest.raises(StudyRefused):
            integrity.overlap_check(cfg, first, dev)


# ------------------------------------------------------------------------ G3/G4/G7/G8 evaluator
def full_approvals():
    return [ap("G"), ap("J", step="issue"), ap("J", step="run")]


def test_evaluator_one_run_with_approvals_phrase_lock_and_sealed_access(tmp_path):
    root = make_repo(tmp_path, [])
    with pytest.raises(StudyRefused, match="approval item G"):
        evaluator.register(root, "TST")
    (root / "experiments/TST/approvals.json").write_text(
        json.dumps({"approvals": full_approvals()})
    )
    commit(root, "approvals")
    evaluator.register(root, "TST")
    with pytest.raises(StudyRefused, match="committed"):
        evaluator.issue_approval(root, "TST")
    commit(root, "register")
    with pytest.raises(StudyRefused, match="a registration exists"):
        evaluator.register(root, "TST")
    phrase = evaluator.issue_approval(root, "TST")
    reg = json.loads((root / "experiments/TST/registration.json").read_text())
    assert phrase not in json.dumps(reg) and reg["approval"]["phrase_sha256"]
    commit(root, "phrase")
    calls = []

    def run(root, registration, window):
        calls.append(window)
        access.require_access(Path("data/raw") / f"{access.EVAL_STORE_PREFIX}TST" / "x.csv")
        return {"final_verdict": "INCONCLUSIVE"}

    with pytest.raises(StudyRefused, match="phrase"):
        evaluator.evaluate(root, "TST", "APPROVED-wrong", run)
    assert calls == [] and not (root / "experiments/TST/LOCK").exists()
    out = json.loads(evaluator.evaluate(root, "TST", phrase, run).read_text())
    assert len(calls) == 1 and out["operational_approval"] == "NOT_GRANTED"
    assert "does not change T7" in out["t7_comparison_note"]
    log = subprocess.run(
        ["git", "log", "--format=%s"], cwd=root, capture_output=True, text=True
    ).stdout
    assert "TST evaluation lock" in log
    commit(root, "result")
    assert integrity.single_commit_unchanged(root, "experiments/TST/result.json")
    with pytest.raises(StudyRefused):
        evaluator.evaluate(root, "TST", phrase, run)
    git(root, "rm", "-q", "experiments/TST/LOCK", "experiments/TST/result.json")
    commit(root, "try to undo")
    with pytest.raises(StudyRefused, match="history"):
        evaluator.evaluate(root, "TST", phrase, run)
    assert len(calls) == 1


def test_evaluation_refused_when_material_or_t7_changes(tmp_path):
    root = make_repo(tmp_path, full_approvals())
    evaluator.register(root, "TST")
    commit(root, "register")
    phrase = evaluator.issue_approval(root, "TST")
    commit(root, "phrase")
    cfg = yaml.safe_load((root / "config/studies/TST.yaml").read_text())
    cfg["question"] = "changed after registration"
    (root / "config/studies/TST.yaml").write_text(yaml.safe_dump(cfg))
    commit(root, "edit")
    with pytest.raises(StudyRefused, match="material changed"):
        evaluator.evaluate(root, "TST", phrase, lambda **k: {})
    git(root, "revert", "--no-edit", "HEAD")
    (root / "experiments/oos/result.json").write_text(json.dumps({"final_verdict": "PASS"}))
    commit(root, "tamper with T7")
    with pytest.raises(StudyRefused, match="T7 records changed"):
        evaluator.evaluate(root, "TST", phrase, lambda **k: {})


# ----------------------------------------------------------------------------- G6 sample gate
def test_sample_gate_answers_one_bit_once_per_approved_checkpoint(tmp_path):
    root = make_repo(tmp_path, [ap("G"), ap("I", checkpoint=504)])
    evaluator.register(root, "TST")
    commit(root, "register")
    seen = []

    def count(rows):
        access.require_access(Path("data/raw") / f"{access.EVAL_STORE_PREFIX}TST")
        seen.append(rows)
        return 71

    with pytest.raises(StudyRefused, match="checkpoint"):
        sample_gate(root, "TST", 500, count)
    with pytest.raises(StudyRefused, match="approval item I"):
        sample_gate(root, "TST", 567, count)
    assert sample_gate(root, "TST", 504, count) is True
    with pytest.raises(StudyRefused, match="already"):
        sample_gate(root, "TST", 504, count)
    last = json.loads(access_log.log_path(root, "TST").read_text().splitlines()[-1])
    assert last["details"] == {"checkpoint": 504, "enough": True} and "71" not in json.dumps(last)
    assert seen == [504]


# ----------------------------------------------------------------------------- G9 static checks
STUDY = ROOT / "src" / "soxl_alert" / "study"


def names_in(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    names |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    strings = {
        n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    return names, strings


def test_study_package_has_no_direct_data_paths():
    for path in STUDY.glob("*.py"):
        names, strings = names_in(path)
        assert not {"FINAL_EVALUATION_TOKEN", "final_oos_rows", "read_csv"} & names, path
        if path.name != "context.py":
            assert not {"load_source", "build_dataset"} & names, path
        if path.name not in ("access.py", "evaluator.py", "gate.py"):
            assert "granted" not in names, path
        if path.name != "access.py":
            assert not any("soxl_alert_store_eval" in s for s in strings), path


def test_guards_are_load_bearing(tmp_path, monkeypatch):
    """Fault injection: disabling a guard lets the forbidden call through."""
    (tmp_path / "data").mkdir()
    fake_eval_store(tmp_path)
    monkeypatch.setattr(access, "require_access", lambda path: None)
    assert len(store.load_store_market(tmp_path, "SOXL", role="eval:TST").frame) == 1
    monkeypatch.undo()
    root = make_repo(tmp_path / "r", [])
    monkeypatch.setattr(approvals, "require", lambda *a, **k: {})
    evaluator.register(root, "TST")  # without approval G, only because the check was removed


# ----------------------------------------------------------------------------- real repository
def test_s2_configuration_approvals_and_t7_records():
    cfg = load_study(ROOT, "S2")
    assert integrity.t7_problems(ROOT, cfg) == []
    assert (
        cfg.unblock["decision"] == "D1-B" and str(cfg.unblock["label_outcome_max"]) == "2026-11-03"
    )
    assert cfg.embargo_sessions == 5 and cfg.new_data_first_bar == dt.date(2026, 11, 4)
    items = {(e["item"], e["decision"]) for e in approvals.entries(ROOT, "S2")}
    assert items == {
        ("A", "approved"),
        ("B", "approved"),
        ("C", "approved"),
        ("D", "approved"),
        ("E", "deferred"),
        # user decisions 2026-11-09 (decision record sections 21-22)
        ("E", "approved"),
        ("F", "approved"),
    }
    for item in "EF":
        approvals.require(ROOT, "S2", item, use_git=False)
    for item in "GHIJKL":
        with pytest.raises(StudyRefused):
            approvals.require(ROOT, "S2", item, use_git=False)
    assert not (ROOT / "experiments/S2/registration.json").exists()
    assert not (ROOT / store.role_paths("eval:S2")[0]).exists()
