"""Tests for the audit fixes (reports/phase8c_sim_v2_4_independent_audit.md, M1-M5, m2-m7).

Non-plan mini context (processes Y1/Y2) and fixed synthetic files only; the plan's cell
list and truth table are only read (byte regeneration, L12), never simulated."""

import copy
import json
import os
import signal
import time
from multiprocessing import get_context
from pathlib import Path

import pytest

from experiments.phase8c.sim_main import common as cm
from experiments.phase8c.sim_main import shards as sh
from experiments.phase8c.sim_main import stages
from experiments.phase8c.sim_main import validate as V
from experiments.phase8c.sim_main.tests import test_pipeline as T

YES = T.YES


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch):
    monkeypatch.setattr(sh, "CHUNK_CELLS", 3)


def _tables():
    if not hasattr(_tables, "t"):
        _tables.t = T._mini(Path("/tmp/unused")).tables
    return _tables.t


def mini(tmp):
    c = T._mini(Path(tmp))
    c.tables = _tables()
    return c


def tree(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(Path(root).rglob("*"))
        if p.is_file() and "meta" not in p.name and not p.name.endswith("_record.json")
    }


def force_selection(ctx, primary="DM_NW5", sens="MBB_L10"):
    p = ctx.outdir / "selection_record.json"
    sel = json.loads(p.read_text())
    for L in sel["per_length"].values():
        L["primary"], L["sensitivity"] = primary, sens
    p.write_bytes(cm.dumps(sel))


def force_length(ctx, length, methods):
    p = ctx.outdir / "length_record.json"
    r = json.loads(p.read_text())
    r["selected_length"], r["methods_at_selected_length"] = length, methods
    r["status"] = "LENGTH_SELECTED" if length else "NOT_DECIDABLE_AT_THIS_SCALE"
    p.write_bytes(cm.dumps(r))


# ---- M1 -----------------------------------------------------------------------------


def test_m1_damaged_files_count_as_not_done_and_are_recomputed(tmp_path):
    ref = mini(tmp_path / "ref")
    assert stages.run_stage(ref, "S") == "DONE"
    ctx = mini(tmp_path / "dmg")
    assert stages.run_stage(ctx, "S") == "DONE"
    jp0, _, mp0 = sh.shard_paths(ctx, "S", 0)
    jp1, _, mp1 = sh.shard_paths(ctx, "S", 1)
    mp0.write_bytes(mp0.read_bytes()[:10])  # torn meta
    jp1.write_bytes(jp1.read_bytes()[:50])  # torn result
    assert sh.shard_state(ctx, "S", 0) == "damaged" and sh.shard_state(ctx, "S", 1) == "damaged"
    acc = sh.cpu_accounting(ctx)
    assert acc["damaged_meta"] == ["S/shard_00000.meta.json"]
    assert stages.run_stage(ctx, "S") == "DONE"
    assert tree(ctx.outdir) == tree(ref.outdir)
    assert not list(ctx.outdir.rglob(".*.tmp-*"))


def _run_s(outdir):
    ctx = mini(outdir)
    stages.run_stage(ctx, "S")


def test_m1_sigkill_mid_stage_then_resume_equals_one_shot(tmp_path):
    ref = mini(tmp_path / "ref")
    t0 = time.monotonic()
    stages.run_stage(ref, "S")
    full = time.monotonic() - t0
    for k, frac in enumerate((0.25, 0.5, 0.75)):
        out = tmp_path / f"kill{k}"
        proc = get_context("fork").Process(target=_run_s, args=(out,))
        proc.start()
        time.sleep(full * frac)
        os.kill(proc.pid, signal.SIGKILL)
        proc.join()
        assert proc.exitcode == -signal.SIGKILL
        ctx = mini(out)
        assert stages.run_stage(ctx, "S") == "DONE"
        assert tree(ctx.outdir) == tree(ref.outdir)


# ---- M2 -----------------------------------------------------------------------------


def test_m2_reproduce_without_selected_length(tmp_path):
    ctx = mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx)
    force_selection(ctx)
    stages.run_stage(ctx, "C", committed=YES)
    stages.length_record(ctx, committed=YES)
    force_length(ctx, None, None)
    rec = json.loads(stages.reproduce(ctx, committed=YES).read_text())
    assert rec["stages"]["V"]["status"] == "NOT_APPLICABLE (NOT_DECIDABLE_AT_THIS_SCALE)"
    assert rec["stages"]["S"]["cells_recomputed"] > 0 and rec["stages"]["C"]["mismatches"] == []
    assert rec["status"] == "REPRODUCED"


# ---- M3 -----------------------------------------------------------------------------


def test_m3_freeze_hashes_detect_a_changed_table(tmp_path, monkeypatch):
    files = {}
    for key in ("truth_table", "generator_record", "pilot_record", "freeze_1_record", "cell_list"):
        f = tmp_path / f"{key}.json"
        f.write_text(json.dumps({"k": key}))
        files[key] = f
    monkeypatch.setattr(cm, "TRUTH_TABLE", files["truth_table"])
    monkeypatch.setattr(cm, "GEN_RECORD", files["generator_record"])
    monkeypatch.setattr(cm, "PILOT_RECORD", files["pilot_record"])
    monkeypatch.setattr(cm, "FREEZE1", files["freeze_1_record"])
    monkeypatch.setattr(cm, "CELL_LIST", files["cell_list"])
    plan = {"freeze_record": {k: {"sha256": cm.sha256_file(f)} for k, f in files.items()}}
    assert all(v["match"] for v in V.freeze_hashes(plan).values())
    files["truth_table"].write_text(json.dumps({"k": "changed strength"}))
    fh = V.freeze_hashes(plan)
    assert not fh["truth_table"]["match"] and fh["cell_list"]["match"]
    assert V.c6(plan, {}, [], {})["result"] == "FAIL"


# ---- M4 and m6 ------------------------------------------------------------------------


def test_m4_provenance_manifest_and_c15(tmp_path):
    ctx = mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx)
    body = json.loads(sh.shard_paths(ctx, "S", 0)[0].read_text())
    assert body["code_tree"] == ctx.code_tree and body["lock_sha256"] == ctx.lock_sha
    sel = json.loads((ctx.outdir / "selection_record.json").read_text())
    results = [p for p in (ctx.outdir / "S").glob("shard_*.json") if "meta" not in p.name]
    assert sel["code_tree"] == ctx.code_tree and len(sel["shards"]) == len(results)
    args = (ctx.outdir, ctx.plan, ctx.plan_sha, ctx.cell_list_sha)
    assert V.c15(*args, ctx.code_tree, ctx.lock_sha)["result"] == "PASS"
    assert V.c15(*args, {"sim_main": "other"}, ctx.lock_sha)["result"] == "FAIL"
    # an existing shard from other code is refused, not reused or recomputed
    other = mini(tmp_path)
    other.code_tree = {"sim_main": "other"}
    with pytest.raises(SystemExit):
        stages.run_stage(other, "S")
    # m6: C shards whose methods differ from the committed selection record
    force_selection(ctx)
    stages.run_stage(ctx, "C", committed=YES)
    force_selection(ctx, "DM_NW10", "MBB_L20")
    assert "methods or B" in V.c15(*args, ctx.code_tree, ctx.lock_sha)["reason"]
    with pytest.raises(SystemExit):
        stages.run_stage(ctx, "C", committed=YES)


def test_m4_record_manifest_detects_changed_shard(tmp_path):
    ctx = mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx)
    jp = sh.shard_paths(ctx, "S", 0)[0]
    jp.write_bytes(jp.read_bytes().replace(b'"reps":6', b'"reps":6 '))
    r = V.c15(ctx.outdir, ctx.plan, ctx.plan_sha, ctx.cell_list_sha, ctx.code_tree, ctx.lock_sha)
    assert r["result"] == "FAIL" and "changed" in r["reason"]


# ---- M5 -----------------------------------------------------------------------------


def test_m5_k11_only_when_a_stage_starts(tmp_path):
    ctx = mini(tmp_path)
    mbl, _ = stages.methods_for(ctx, "S")
    parts = sh.partition(sh.stage_cells(ctx, "S", mbl))
    sh.run_shard(ctx, "S", 0, parts[0], mbl)
    mp = sh.shard_paths(ctx, "S", 0)[2]
    meta = json.loads(mp.read_text())
    meta["cpu_seconds"] = 1e9
    mp.write_bytes(cm.dumps(meta))
    assert stages.run_stage(ctx, "S") == "DONE"  # a started stage runs to its end
    stages.selection_record(ctx)
    assert stages.run_stage(ctx, "C", committed=YES) == "INCOMPLETE"  # next stage refused
    assert not (ctx.outdir / "C").exists() or not list((ctx.outdir / "C").glob("shard_*"))


# ---- m2 -----------------------------------------------------------------------------


def test_m2_seed_collision_check():
    assert V.seed_collisions([1, 2, 3])["collisions"] == 0
    assert V.seed_collisions([5, 2, 5, 9, 2])["collisions"] == 2
    ctx = mini(Path("/tmp/unused2"))
    plan = copy.deepcopy(ctx.plan)
    seeds = V.all_seeds(plan, ctx.cells, "p" * 64, "c" * 64)
    reps = sum(
        sum(c["reps_per_stage"].values()) for c in ctx.cells if c["generator_status"] == "OK"
    )
    assert len(seeds) == reps + 2 * len(plan["cells"]["lengths"]) * (60 + 1 + 6 * 6)
    assert V.seed_collisions(seeds)["collisions"] == 0


# ---- m3 -----------------------------------------------------------------------------


def test_m3_advance_starts_v_and_final_record(tmp_path):
    ctx = mini(tmp_path)
    assert stages.advance(ctx) == "COMMIT selection_record.json"
    assert (
        stages.advance(ctx, committed=lambda p: False) == "WAITING_FOR_COMMIT selection_record.json"
    )
    force_selection(ctx)
    assert stages.advance(ctx, committed=YES) == "COMMIT length_record.json"
    force_length(ctx, 64, ["DM_NW5", "MBB_L10"])
    fin = json.loads(stages.final_record(ctx, committed=YES).read_text())
    assert (
        fin["status"] == "INCOMPLETE_V" and fin["final_selection_priority"]["6"] == "INCOMPLETE_V"
    )
    assert stages.advance(ctx, committed=YES) == "COMMIT verification_record.json"
    assert stages.advance(ctx, committed=YES) == "FINAL"
    fin = json.loads((ctx.outdir / "final_status_record.json").read_text())
    assert fin["status"] in ("CONFIRMED", "TARGET_NOT_CONFIRMED", "SIZE_NOT_CONFIRMED")
    assert set(fin["final_selection_priority"]) == {str(i) for i in range(1, 8)}


def test_m3_not_decidable_final(tmp_path):
    ctx = mini(tmp_path)
    stages.advance(ctx)
    force_selection(ctx)
    stages.advance(ctx, committed=YES)
    force_length(ctx, None, None)
    assert stages.advance(ctx, committed=YES) == "NOT_DECIDABLE_AT_THIS_SCALE"
    fin = json.loads((ctx.outdir / "final_status_record.json").read_text())
    assert fin["status"] == "NOT_DECIDABLE_AT_THIS_SCALE"
    with pytest.raises(SystemExit):
        stages.run_stage(ctx, "V", committed=YES)


# ---- m4 -----------------------------------------------------------------------------


def test_m4_regeneration_l12_and_c13():
    plan = json.loads(cm.PLAN.read_text())
    cells_bytes = cm.CELL_LIST.read_bytes()
    truth = cm.load_json(cm.TRUTH_TABLE)
    grec = cm.load_json(cm.GEN_RECORD)
    assert V.regenerate_cell_list(plan, truth) == cells_bytes
    c7 = V.c7(plan, cells_bytes, json.loads(cells_bytes), grec, truth)
    assert c7["result"] == "PASS" and c7["regeneration_identical"]
    c4 = {"result": "PASS", "constraints": {"L12": "DEFERRED"}}
    assert V.c4_full(c4, plan, cells_bytes, grec)["constraints"]["L12"] == "PASS"
    bad = copy.deepcopy(plan)
    bad["confirmation_items"]["K12_cell_list_sha256"]["value"] = "0" * 64
    assert V.c4_full(c4, bad, cells_bytes, grec)["result"] == "FAIL"


def test_m4_c13_requires_committed_records(tmp_path):
    (tmp_path / "selection_record.json").write_bytes(
        cm.dumps({"plan_sha256": "p", "cell_list_sha256": "c"})
    )
    assert V.c13(tmp_path, "p", "c", committed=YES)["result"] == "PASS"
    assert V.c13(tmp_path, "p", "c", committed=lambda p: False)["result"] == "FAIL"


def test_m4_c14_v_reads_length_record_only(tmp_path):
    ctx = mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx)
    force_selection(ctx)
    stages.run_stage(ctx, "C", committed=YES)
    stages.length_record(ctx, committed=YES)
    with pytest.raises(SystemExit):  # uncommitted length record: V refuses
        stages.run_stage(ctx, "V", committed=lambda p: p.name != "length_record.json")
    force_length(ctx, 80, ["MBB_L10"])  # differs from the selection record on purpose
    assert stages.run_stage(ctx, "V", committed=YES) == "DONE"
    body = json.loads(sh.shard_paths(ctx, "V", 0)[0].read_text())
    assert {
        r["methods"] == ["MBB_L10"] and r["cell_id"].endswith("|80") for r in body["cells"]
    } == {True}


# ---- m5 -----------------------------------------------------------------------------


def test_m5_entry_points_check_the_approval(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a cell was generated")

    monkeypatch.setattr(sh, "generate", boom)
    monkeypatch.setattr(V, "validate", lambda **k: {"status": "READY_FOR_USER_APPROVAL"})
    ctx = mini(tmp_path)
    ctx.guard = None
    for fn in (
        lambda: stages.run_stage(ctx, "S"),
        lambda: stages.selection_record(ctx),
        lambda: stages.reproduce(ctx),
        lambda: stages.advance(ctx),
        lambda: stages.length_record(ctx),
        lambda: stages.verification_record(ctx),
    ):
        with pytest.raises(SystemExit):
            fn()
