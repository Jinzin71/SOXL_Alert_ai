"""Tests for the follow-up audit N-1, N-2, N-3 and the external anchors. Non-plan mini
context (Y1/Y2) and temporary git repositories only."""

import json
import subprocess

import pytest

from experiments.phase8c.sim_main import common as cm
from experiments.phase8c.sim_main import run, stages
from experiments.phase8c.sim_main import shards as sh
from experiments.phase8c.sim_main import validate as V
from experiments.phase8c.sim_main.tests import test_audit_fixes as A
from experiments.phase8c.sim_main.tests import test_pipeline as T

YES = T.YES


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch):
    monkeypatch.setattr(sh, "CHUNK_CELLS", 3)


def _s_record(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")
    stages.selection_record(ctx, committed=YES)
    return ctx


def recommitted(name):
    """A shard file that was edited and committed a second time: committed, but not once."""

    def check(path, once=False):
        return not (once and path.name == name)

    return check


# ---- N-1 -----------------------------------------------------------------------------


def test_n1_recommitted_shard_refused_everywhere(tmp_path, monkeypatch):
    ctx = _s_record(tmp_path, monkeypatch)
    name = sh.shard_paths(ctx, "S", 2)[0].name
    chk = recommitted(name)
    with pytest.raises(SystemExit, match="not committed exactly once"):
        stages.run_stage(A.mini(tmp_path), "C", committed=chk)
    r13 = V.c13(A.mini(tmp_path), committed=chk, shallow=False)
    assert r13["result"] == "FAIL" and "exactly once" in r13["reason"]
    r15 = V.c15(
        ctx.outdir,
        ctx.plan,
        ctx.plan_sha,
        ctx.cell_list_sha,
        ctx.code_tree,
        ctx.lock_sha,
        committed=chk,
    )
    assert r15["result"] == "FAIL" and "N-1" in r15["reason"]
    # the same check stops a record being written from a re-committed shard
    meta = sh.shard_paths(ctx, "S", 1)[2].name
    stages.record_path(ctx, "S").unlink()
    with pytest.raises(SystemExit, match="exactly once"):
        stages.selection_record(ctx, committed=recommitted(meta))


def test_n1_edited_shard_then_record_is_refused(tmp_path, monkeypatch):
    # the follow-up audit's path: edit a committed shard outside the Q17 sample, fix its
    # meta hash, commit again, then write the record from it
    T.fixed_choice(monkeypatch)
    ctx = A.mini(tmp_path)
    stages.run_stage(ctx, "S")
    cells = sh.stage_cells(ctx, "S", {L: ctx.methods for L in ctx.plan["cells"]["lengths"]})
    sample = {c["cell_id"] for c in stages.reproduction_cells(ctx, cells)}
    parts = sh.partition(cells)
    idx = next(
        i
        for i, p in enumerate(parts)
        for c in p
        if c["block"] == "Z" and c["cell_id"] not in sample
    )
    jp, _, mp = sh.shard_paths(ctx, "S", idx)
    body = json.loads(jp.read_text())
    body["cells"][0]["failed"] = [body["cells"][0]["reps"]] * len(body["cells"][0]["failed"])
    data = cm.dumps(body)
    jp.write_bytes(data)
    meta = json.loads(mp.read_text())
    meta["result_sha256"] = cm.sha256_bytes(data)
    mp.write_bytes(cm.dumps(meta))
    chk = recommitted(jp.name)
    with pytest.raises(SystemExit, match="exactly once"):
        stages.selection_record(ctx, committed=chk)


# ---- N-2 -----------------------------------------------------------------------------


def _git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )


def test_n2_shallow_clone_refused(tmp_path):
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-q")
    f = origin / "v2_4_selection_record.json"
    f.write_text("{}")
    _git(origin, "add", f.name)
    _git(origin, "commit", "-q", "-m", "a")
    f.write_text('{"x": 1}')
    _git(origin, "commit", "-q", "-am", "b")
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{origin}", "shallow")
    shallow = tmp_path / "shallow"
    assert not cm.is_shallow(origin) and cm.is_shallow(shallow)
    assert cm.commit_count(shallow / f.name, shallow) == 1  # the hidden second commit
    assert not cm.committed_check(shallow / f.name, once=True, cwd=shallow)
    assert not cm.committed_check(f, once=True, cwd=origin)  # two commits in the full repo
    assert V.c17({}, {}, "", {}, shallow=True)["result"] == "FAIL"
    ctx = A.mini(tmp_path / "out")
    assert V.c13(ctx, committed=YES, shallow=True)["result"] == "FAIL"
    assert V.c13(ctx, committed=YES, shallow=False)["result"] == "PASS"


# ---- N-3 -----------------------------------------------------------------------------


EDITS_S = {
    "ranking_power_size_adjusted": lambda r: r.__setitem__(
        "ranking_power_size_adjusted", {m: 0.99 for m in r["ranking_power_size_adjusted"]}
    ),
    "ties": lambda r: r.__setitem__("ties", r["ties"] + ["SB_L40"]),
    "c_M_L": lambda r: r.__setitem__("c_M_L", {m: -1.0 for m in r["c_M_L"]}),
    "size_criterion": lambda r: r["size_criterion"]["DM_NW5"].__setitem__("pooled_mean", 0.0),
}


@pytest.mark.parametrize("field", sorted(EDITS_S))
def test_n3_non_decision_fields_of_selection(tmp_path, monkeypatch, field):
    ctx = _s_record(tmp_path, monkeypatch)
    p = stages.record_path(ctx, "S")
    rec = json.loads(p.read_text())
    EDITS_S[field](rec["per_length"]["64"])
    p.write_bytes(cm.dumps(rec))
    r = V.c13(A.mini(tmp_path), committed=YES, shallow=False)
    assert r["result"] == "FAIL" and "record differs" in r["reason"]


def test_n3_median_wilson_and_median_power(tmp_path, monkeypatch):
    T.fixed_choice(monkeypatch, length=64)
    ctx = A.mini(tmp_path)
    for _ in range(4):
        stages.advance(ctx, committed=YES)
    for st, edit in (
        ("C", lambda r: r["per_length"]["64"].__setitem__("median_wilson", 0.5)),
        ("V", lambda r: r.__setitem__("median_power", 0.123)),
    ):
        p = stages.record_path(ctx, st)
        orig = p.read_bytes()
        rec = json.loads(orig)
        edit(rec)
        p.write_bytes(cm.dumps(rec))
        r = V.c13(A.mini(tmp_path), committed=YES, shallow=False)
        assert r["result"] == "FAIL" and "record differs" in r["reason"]
        p.write_bytes(orig)
    assert V.c13(A.mini(tmp_path), committed=YES, shallow=False)["result"] == "PASS"


# ---- external anchors -----------------------------------------------------------------


def test_commit_files_listed_with_sha(tmp_path, monkeypatch):
    ctx = _s_record(tmp_path, monkeypatch)
    entries = stages.commit_manifest(ctx, "S")
    assert entries[0]["path"] == str(stages.record_path(ctx, "S"))
    assert all(e["sha256"] == cm.sha256_file(e["path"]) for e in entries)
    shard_json = [
        e
        for e in entries
        if e["path"].endswith(".json")
        and "/S/" in e["path"]
        and not e["path"].endswith(".meta.json")
    ]
    assert len(shard_json) == len(json.loads(stages.record_path(ctx, "S").read_text())["shards"])
    text = run.format_commit_files(entries)
    assert text.splitlines()[0].startswith("COMMIT_FILES")
    assert text.splitlines()[1] == f"{entries[0]['sha256']}  {entries[0]['path']}"
