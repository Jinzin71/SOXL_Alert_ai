"""End-to-end mechanics on a NON-PLAN mini context (processes Y1/Y2, lengths 64/80, a few
replicates, small B): determinism, resume, records, V, reproduction, K11 stop,
refusal, STRUCTURALLY_UNREACHABLE exclusion. No plan cell or plan process is used and no
rate is printed or asserted on (no size, power or ranking measurement)."""

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from experiments.phase8c.exact_truth.kernels import Exact, Grid
from experiments.phase8c.sim_main import common as cm
from experiments.phase8c.sim_main import generation, run, stages
from experiments.phase8c.sim_main import shards as sh
from experiments.phase8c.sim_main.generation import CellSpec, Tables, generate, spec_for

GRID = Grid(n_z=401, n_gh=16, n_x=401)
PROCS = {
    "Y1": {"kind": "ar", "rho": 0.8, "sigma": 0.5, "rate": 0.15},
    "Y2": {
        "kind": "rs",
        "rho": 0.85,
        "sigma": 0.5,
        "rate": 0.15,
        "kappa": 2.0,
        "p_ct": 0.02,
        "p_tc": 0.05,
    },
}
LENGTHS = (64, 80)
PLAN_SHA = "0" * 64


def YES(path, once=False):
    """Commit check replaced in the sandbox (no git): every file counts as committed once."""
    return True


def NO(path, once=False):
    return False


def fixed_choice(mp, primary="DM_NW5", sens="MBB_L10", length=64):
    """Test-only injection: replace the selection and length rules by fixed answers so the
    record pipeline is exercised; records are still written and re-checked by the same
    (patched) computation, as in production. Not a measurement of any method."""
    from experiments.phase8c.sim_main import criteria

    status = "SELECTED" if sens else "NO_SENSITIVITY_METHOD"
    mp.setattr(
        criteria,
        "select",
        lambda adm, power, order, reps: {
            "primary": primary,
            "sensitivity": sens,
            "status": status,
            "ties": [primary],
        },
    )
    mp.setattr(criteria, "choose_length", lambda per, u6: length)


def NO_GUARD():
    """Explicit test injection: the approval check is bypassed only here (audit m5)."""
    return None


def _plan():
    plan = json.loads(cm.PLAN.read_text())
    plan = copy.deepcopy(plan)
    plan["cells"]["lengths"] = list(LENGTHS)
    plan["confirmation_items"]["K6_bootstrap_reps"]["value"] = {"S": 19, "C": 29, "V": 29}
    return plan


def _cell(cid, role, scen=False, status="OK", stages_=("S", "C", "V")):
    block, pid, info, fam, target, d, n = cid.split("|")
    reps = {"S": 6, "C": 8, "V": 8}
    st = [s for s in stages_ if s in reps]
    return {
        "cell_id": cid,
        "block": block,
        "process": pid,
        "information": info,
        "family": fam,
        "degradation": d,
        "length": int(n),
        "target": target,
        "role": role,
        "in_scenario_set": scen,
        "groups": {"information": info, "process_family": "AR_P01_P08", "degradation": d},
        "stages": st,
        "reps_per_stage": {s: reps[s] for s in st},
        "generator_status": status,
        "status_reason": "" if status == "OK" else "test",
    }


def _mini(tmp):
    cells, probs = [], {}
    for n in LENGTHS:
        for p in PROCS:
            cells.append(_cell(f"Z|{p}|different|none|0|D0|{n}", "SIZE_BOUNDARY"))
            cells.append(_cell(f"Z|{p}|different|none|0|D2|{n}", "SIZE_BOUNDARY"))
            cells.append(_cell(f"Z|{p}|shared|F1-F2|0|D0|{n}", "SIZE_BOUNDARY"))
            cells.append(_cell(f"PW|{p}|different|F1|0.001|D0|{n}", "POWER", scen=True))
            cells.append(_cell(f"PW|{p}|different|F3|0.001|D2|{n}", "POWER", scen=True))
            cells.append(
                _cell(
                    f"PW|{p}|different|F4|0.001|D1|{n}",
                    "POWER",
                    scen=True,
                    status="STRUCTURALLY_UNREACHABLE",
                )
            )
            cells.append(
                _cell(f"D3|{p}|different|F1x2|computed|D3|{n}", "REPORT_ONLY", stages_=("C", "V"))
            )
            probs[f"D2|{p}|F3|0.001|{n}"] = {"strength": 1.4, "truth_base": 0.0011}
            probs[f"H0EQ_D2|{p}|{n}"] = {"strength": None, "truth_base": 0.0}
        for p in PROCS:
            probs[f"D0|{p}|F1|0.001"] = {"strength": 1.3, "truth_base": 0.001}
            probs[f"D0|{p}|F2|0.001"] = {"strength": 0.8, "truth_base": 0.001}
            probs[f"D3|{p}"] = {"strength": None, "truth_base": 0.002}
    cells.sort(key=lambda c: c["cell_id"])
    a_values = {p: Exact(PROCS[p], GRID).a for p in PROCS}
    tables = Tables(PROCS, a_values, grid=GRID)
    return sh.Context(
        plan=_plan(),
        plan_sha=PLAN_SHA,
        cells=cells,
        truth={"problems": probs},
        tables=tables,
        outdir=Path(tmp),
        cell_list_sha="1" * 64,
        code_tree={"sim_main": "t" * 40},
        lock_sha="l" * 64,
        guard=NO_GUARD,
    )


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    return _mini(tmp_path_factory.mktemp("run1"))


def _tree_bytes(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(Path(root).rglob("*"))
        if p.is_file() and "meta" not in p.name
    }


def test_shared_without_distortion_gives_zero_d(ctx):
    spec = CellSpec(
        "Z|Y1|shared|none|0|D0|64", "Y1", 64, "shared", "D0", "obs", "obs", None, None, None, None
    )
    d, _ = generate(spec, ctx.tables, PLAN_SHA, "S", [0, 1])
    assert np.all(d == 0.0)


def test_h0_eq_has_no_distortion_and_same_kind(ctx):
    c = next(c for c in ctx.cells if c["cell_id"].startswith("Z|Y1|different|none|0|D0"))
    s = spec_for(c, ctx.truth["problems"])
    assert s.comp_family is None and s.new_family is None and s.new_kind == s.comp_kind


def test_replicates_independent_of_batching(ctx):
    spec = spec_for(ctx.cells[0], ctx.truth["problems"])
    d_all, _ = generate(spec, ctx.tables, PLAN_SHA, "C", [0, 1, 2, 3])
    d_two, _ = generate(spec, ctx.tables, PLAN_SHA, "C", [2, 3])
    assert np.array_equal(d_all[2:], d_two)


def test_unreachable_excluded_from_stage_cells(ctx):
    sc = sh.stage_cells(ctx, "S", {L: ctx.methods for L in LENGTHS})
    assert not any(c["generator_status"] != "OK" for c in sc)
    assert sum(c["in_scenario_set"] for c in sc) == 2 * 2 * 2


def test_full_pipeline_deterministic_resume_and_reproduce(ctx, tmp_path, monkeypatch):
    monkeypatch.setattr(sh, "CHUNK_CELLS", 3)
    fixed_choice(monkeypatch)
    # one-shot run in ctx.outdir
    assert stages.run_stage(ctx, "S") == "DONE"
    stages.selection_record(ctx, committed=YES)
    # resumed run elsewhere: a few shards, stop, then finish
    ctx2 = _mini(tmp_path / "run2")
    ctx2.tables = ctx.tables
    mbl, _ = stages.methods_for(ctx2, "S")
    parts = sh.partition(sh.stage_cells(ctx2, "S", mbl))
    sh.run_shard(ctx2, "S", 1, parts[1], mbl)
    assert stages.run_stage(ctx2, "S") == "DONE"
    stages.selection_record(ctx2, committed=YES)
    a, b = _tree_bytes(ctx.outdir), _tree_bytes(ctx2.outdir)
    a = {k: v for k, v in a.items() if not k.endswith("_record.json")}
    b = {k: v for k, v in b.items() if not k.endswith("_record.json")}
    assert a == b and len(a) > 0
    sel = json.loads(stages.record_path(ctx, "S").read_text())
    assert sel["plan_sha256"] == PLAN_SHA and set(sel["per_length"]) == {"64", "80"}
    # C refuses while the selection record is not committed
    with pytest.raises(SystemExit):
        stages.run_stage(ctx, "C", committed=NO)
    assert stages.run_stage(ctx, "C", committed=YES) == "DONE"
    stages.length_record(ctx, committed=YES)
    assert stages.run_stage(ctx, "V", committed=YES) == "DONE"
    v = json.loads(stages.verification_record(ctx, committed=YES).read_text())
    assert v["status"] in ("CONFIRMED", "TARGET_NOT_CONFIRMED", "SIZE_NOT_CONFIRMED")
    rep = json.loads(stages.reproduce(ctx, committed=YES).read_text())
    assert rep["status"] == "REPRODUCED"
    from experiments.phase8c.sim_main.report import stage_report

    r = json.loads(stage_report(ctx, "C", committed=YES).read_text())
    assert all(
        "STRUCTURALLY_UNREACHABLE" not in json.dumps(x["cells"]) for x in r["lengths"].values()
    )


def test_k11_stop_at_stage_boundary(ctx, tmp_path):
    c2 = _mini(tmp_path / "k11")
    c2.tables = ctx.tables
    (c2.outdir / "S").mkdir(parents=True)
    (c2.outdir / "S" / "x.meta.json").write_bytes(cm.dumps({"cpu_seconds": 1e9}))
    assert stages.run_stage(c2, "S") == "INCOMPLETE"
    assert json.loads((c2.outdir / "incomplete_record.json").read_text())["status"] == "INCOMPLETE"
    assert not list((c2.outdir / "S").glob("shard_*.json"))


def test_refusal_generates_nothing(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a cell was generated")

    monkeypatch.setattr(generation, "generate", boom)
    monkeypatch.setattr(sh, "generate", boom)
    for status in ("NOT_READY", "READY_FOR_USER_APPROVAL"):
        monkeypatch.setattr(run, "validate", lambda s=status, **k: {"status": s, "checks": {}})
        for argv in (
            ["stage", "S"],
            ["record", "S"],
            ["reproduce"],
            ["report", "C"],
            ["next"],
            ["final"],
        ):
            with pytest.raises(SystemExit):
                run.main(argv)


def test_v1_label_identity_on_arrays():
    g = np.random.default_rng(9)
    pi = g.uniform(0.05, 0.5, 200)
    pt, pn = np.clip(pi * 1.2, 0, 1), np.clip(pi * 0.9 + 0.01, 0, 1)
    gt = (pt - pi) ** 2 - (pn - pi) ** 2
    y = g.random((20000, 200)) < pi
    d = (pt - y) ** 2 - (pn - y) ** 2
    se = d.mean(axis=1).std(ddof=1) / np.sqrt(20000)
    assert abs(d.mean() - gt.mean()) < 4 * se


def test_v7_methods_and_criteria_take_no_truth():
    import ast
    import inspect

    from experiments.phase8c.sim_main import criteria, methods

    for mod in (methods, criteria):
        tree = ast.parse(Path(mod.__file__).read_text())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        mods = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        assert not any(x in mods for x in ("generation", "shards", "kernels", "exact_truth"))
        assert not names & {"truth", "pi", "q", "z", "cell_truth"}
    assert list(inspect.signature(methods.run_methods).parameters) == [
        "d",
        "methods",
        "B",
        "rep_seeds",
    ]
