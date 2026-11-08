"""Tests for the second audit (reports/phase8c_sim_v2_4_independent_audit_2.md): M-1,
m-1, m-2, m-3, m-6, m-7. Non-plan mini context (Y1/Y2) and temporary git repositories
only; the plan's freeze-2 record is only read."""

import json
import subprocess
from pathlib import Path

import pytest

from experiments.phase8c.generator import plan_check
from experiments.phase8c.sim_main import common as cm
from experiments.phase8c.sim_main import shards as sh
from experiments.phase8c.sim_main import stages
from experiments.phase8c.sim_main import validate as V
from experiments.phase8c.sim_main.tests import test_audit_fixes as A
from experiments.phase8c.sim_main.tests import test_pipeline as T

YES, NO = T.YES, T.NO


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch):
    monkeypatch.setattr(sh, "CHUNK_CELLS", 3)


def edit(path, fn):
    rec = json.loads(path.read_text())
    fn(rec)
    path.write_bytes(cm.dumps(rec))


# ---- M-1: an edited, re-committed record is refused -------------------------------


def test_m1_edited_selection_record_refused(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx, committed=YES)
    assert V.c13(ctx, committed=YES, shallow=False)["result"] == "PASS"

    def swap(rec):
        for r in rec["per_length"].values():
            r["primary"], r["sensitivity"] = "DM_NW10", "MBB_L20"

    edit(stages.record_path(ctx, "S"), swap)  # as if edited and committed again
    fresh = A.mini(tmp_path)  # a new process: no cached verification
    with pytest.raises(SystemExit, match="decision fields differ"):
        stages.run_stage(fresh, "C", committed=YES)
    c13 = V.c13(A.mini(tmp_path), committed=YES, shallow=False)
    assert c13["result"] == "FAIL" and "decision fields differ" in c13["reason"]


def test_m1_edited_length_record_refused(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch, length=None)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx, committed=YES)
    stages.run_stage(ctx, "C", committed=YES)
    stages.length_record(ctx, committed=YES)

    def select_80(rec):
        rec["selected_length"], rec["status"] = 80, "LENGTH_SELECTED"
        rec["methods_at_selected_length"] = ["DM_NW5", "MBB_L10"]

    edit(stages.record_path(ctx, "C"), select_80)
    fresh = A.mini(tmp_path)
    with pytest.raises(SystemExit):
        stages.run_stage(fresh, "V", committed=YES)
    with pytest.raises(SystemExit):
        stages.advance(A.mini(tmp_path), committed=YES)
    assert V.c13(A.mini(tmp_path), committed=YES, shallow=False)["result"] == "FAIL"
    fin = json.loads(stages.final_record(A.mini(tmp_path), committed=YES).read_text())
    assert fin["status"] == "RECORD_NOT_ACCEPTED"


def test_m1_edited_verification_status_refused(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch, length=64)
    ctx = A.mini(tmp_path)
    for _ in range(4):
        stages.advance(ctx, committed=YES)
    vp = stages.record_path(ctx, "V")
    status = json.loads(vp.read_text())["status"]
    other = "CONFIRMED" if status != "CONFIRMED" else "SIZE_NOT_CONFIRMED"
    edit(vp, lambda r: r.__setitem__("status", other))
    assert V.c13(A.mini(tmp_path), committed=YES, shallow=False)["result"] == "FAIL"


def test_m1_code_commit_is_not_compared(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx, committed=YES)
    edit(stages.record_path(ctx, "S"), lambda r: r.__setitem__("code_commit", "abcdef0"))
    assert V.c13(A.mini(tmp_path), committed=YES, shallow=False)["result"] == "PASS"


def _git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )


def test_m1_record_committed_exactly_once(tmp_path):
    _git(tmp_path, "init", "-q")
    f = tmp_path / "v2_4_selection_record.json"
    f.write_text("{}")
    assert not cm.committed_check(f, once=True, cwd=tmp_path)  # untracked
    _git(tmp_path, "add", f.name)
    _git(tmp_path, "commit", "-q", "-m", "a")
    assert cm.committed_check(f, once=True, cwd=tmp_path)
    f.write_text('{"x": 1}')
    assert not cm.committed_check(f, cwd=tmp_path)  # modified
    _git(tmp_path, "commit", "-q", "-am", "b")
    assert cm.committed_check(f, cwd=tmp_path) and not cm.committed_check(
        f, once=True, cwd=tmp_path
    )


# ---- m-1: the execution entry -------------------------------------------------------


def test_m1_entry_fields_and_committed_file():
    full = {
        "item": "SIM-v2.4-execution",
        "decision": "approved",
        "plan_final_sha256": "P",
        "approval_text_verbatim": "...",
        "approved_at_utc_date": "2026-11-09",
        "authority": "user",
        "cell_list_sha256": "C",
        "code_tree": {"a": "b"},
        "lock_sha256": "L",
        "freeze_2_record_sha256": "F",
    }
    assert V.c9(full, "C", "F", True)["result"] == "PASS"
    assert V.c9(None, "C", "F", True)["result"] == V.PENDING
    for k in ("approval_text_verbatim", "approved_at_utc_date", "freeze_2_record_sha256"):
        e = dict(full)
        e.pop(k)
        assert V.c9(e, "C", "F", True)["result"] == "FAIL"
    assert V.c9({**full, "authority": "delegated"}, "C", "F", True)["result"] == "FAIL"
    assert V.c9(full, "C", "F", False)["result"] == "FAIL"  # sim_approvals.json not committed


# ---- m-2: shards committed before the record ----------------------------------------


def test_m2_record_needs_committed_shards(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")

    def records_only(path, once=False):
        return "shard_" not in path.name

    with pytest.raises(SystemExit, match="commit the"):
        stages.selection_record(ctx, committed=records_only)
    assert not stages.record_path(ctx, "S").exists()
    assert stages.advance(ctx, committed=records_only).startswith("COMMIT_SHARDS S")
    assert stages.selection_record(ctx, committed=YES).exists()


# ---- m-3: a committed record is not rewritten ------------------------------------------


def test_m3_committed_record_not_rewritten(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")
    p = stages.selection_record(ctx, committed=YES)
    before = p.read_bytes()
    with pytest.raises(SystemExit, match="already committed"):
        stages.selection_record(ctx, committed=YES)
    assert p.read_bytes() == before

    def uncommitted(path, once=False):
        return path.name != p.name

    assert stages.selection_record(ctx, committed=uncommitted).exists()  # not yet final


# ---- m-6: the freeze-2 record agrees with plan_final ----------------------------------


def test_m6_freeze2_record_consistency():
    plan = json.loads(cm.PLAN.read_text())
    frec2 = json.loads(cm.FREEZE2.read_text())
    sha, core = cm.sha256_file(cm.PLAN), plan_check.core_sha256(plan)
    assert V.freeze2_problems(plan, frec2, sha, core) == []
    frec2["values"]["K11_cpu_h"] = 950
    assert V.freeze2_problems(plan, frec2, sha, core) == ["values"]


# ---- m-7: reproduction under K11, CPU accumulated --------------------------------------


def test_m7_reproduce_k11_and_accumulated_cpu(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch, length=None)
    ctx = A.mini(tmp_path)
    for _ in range(3):
        stages.advance(ctx, committed=YES)
    stages.reproduce(ctx, committed=YES)
    stages.reproduce(ctx, committed=YES)
    metas = sorted((ctx.outdir / "R").glob("reproduction_*.meta.json"))
    assert len(metas) == 2
    mp = sh.shard_paths(ctx, "S", 0)[2]
    edit(mp, lambda m: m.__setitem__("cpu_seconds", 1e9))
    with pytest.raises(SystemExit, match="K11"):
        stages.reproduce(A.mini(tmp_path), committed=YES)
    inc = json.loads((ctx.outdir / "incomplete_record.json").read_text())
    assert inc["stopped_before_stage"] == "R"
    assert Path(mp).exists()
