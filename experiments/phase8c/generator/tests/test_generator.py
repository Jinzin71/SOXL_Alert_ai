"""Generator G code tests: cell list structure, serialization, refusal, stop rules.

Non-plan processes only where truths are computed (coarse grids); no y, d or methods.
"""

import collections
from pathlib import Path

import pytest

from experiments.phase8c.dg import forbidden_check
from experiments.phase8c.exact_truth.kernels import Grid
from experiments.phase8c.generator import cells as cellmod
from experiments.phase8c.generator import generate, plan_check

COARSE = Grid(n_z=801, n_gh=20, n_x=801)
NONPLAN = {"kind": "ar", "rho": 0.75, "sigma": 0.45, "rate": 0.17}


def test_static_check_clean():
    assert forbidden_check.check_package(Path(generate.__file__).resolve().parent) == []


def test_cell_list_counts_and_order():
    plan = plan_check.load_plan()
    cl = cellmod.build(plan)
    per_len = collections.Counter((c["length"], c["block"]) for c in cl)
    for n in plan["cells"]["lengths"]:
        assert per_len[(n, "Z")] == 100 and per_len[(n, "PW")] == 960
        assert per_len[(n, "D3")] == 10 and per_len[(n, "SX")] == 120
    ids = [c["cell_id"] for c in cl]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    assert sum(c["in_scenario_set"] for c in cl) == 120 * 5
    assert all(c["role"] == "SIZE_BOUNDARY" for c in cl if c["block"] == "Z")
    specs = cellmod.problem_specs(cl)
    kinds = collections.Counter(v["kind"] for v in specs.values())
    assert kinds["D1"] == 800 and kinds["D2"] == 800 and kinds["D0"] == 256
    assert cellmod.serialize(cl) == cellmod.serialize(list(cl))


def test_refuses_without_approval(monkeypatch):
    monkeypatch.setattr(generate, "approved_core", lambda: None)
    with pytest.raises(SystemExit):
        generate.refuse_unless_approved(plan_check.load_plan())


def test_run_process_nonplan(monkeypatch):
    monkeypatch.setattr(generate, "BASE_GRID", COARSE)
    items = [
        ("D0|Y|F1|0.001", {"kind": "D0", "process": "Y", "family": "F1", "target": 0.001}),
        (
            "D2|Y|F1|0.001|20",
            {"kind": "D2", "process": "Y", "family": "F1", "target": 0.001, "length": 20},
        ),
        ("D0|Y|F4|0.5", {"kind": "D0", "process": "Y", "family": "F4", "target": 0.5}),
        ("H0EQ_D2|Y|20", {"kind": "H0EQ_D2", "process": "Y", "length": 20}),
    ]
    out = generate.run_process(("Y", NONPLAN, items))
    assert out["D0|Y|F1|0.001"]["status"] == "OK"
    assert abs(out["D0|Y|F1|0.001"]["truth_base"] - 0.001) < 1e-10
    assert out["D2|Y|F1|0.001|20"]["status"] == "OK" and out["D2|Y|F1|0.001|20"]["min_negative"]
    assert out["D0|Y|F4|0.5"]["status"] == "STRUCTURALLY_UNREACHABLE"
    assert out["H0EQ_D2|Y|20"]["truth_base"] == 0.0


def _cell(cid, block, fam, target, d, n, status, scen=False, proc="P01"):
    return {
        "cell_id": cid,
        "block": block,
        "family": fam,
        "target": target,
        "degradation": d,
        "length": n,
        "generator_status": status,
        "in_scenario_set": scen,
        "process": proc,
    }


def test_stop_conditions():
    ok = [_cell(f"PW{i}", "PW", "F1", "0.001", "D0", 504, "OK", scen=True) for i in range(20)]
    halted, stops, _, _ = generate.stop_conditions(ok)
    assert not halted
    bad = ok + [_cell("Z1", "Z", "F1-F2", "0", "D0", 504, "STRUCTURALLY_UNREACHABLE")]
    assert generate.stop_conditions(bad)[0]
    share = [dict(c) for c in ok]
    for c in share[:3]:
        c["generator_status"] = "STRUCTURALLY_UNREACHABLE"
    halted, stops, _, _ = generate.stop_conditions(share)
    assert halted and stops["scenario_share_over_10pct"]
    mono = ok + [_cell("PW99", "PW", "F2", "0.002", "D2", 504, "NON_MONOTONE")]
    assert generate.stop_conditions(mono)[0]
