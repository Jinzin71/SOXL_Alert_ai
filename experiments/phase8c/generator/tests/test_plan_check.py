"""plan_core hash rule and freeze-1 static checks (no data, no OCRC)."""

import copy

from experiments.phase8c.generator import plan_check


def test_core_hash_ignores_status_and_deferred_k():
    p = plan_check.load_plan()
    h = plan_check.core_sha256(p)
    q = copy.deepcopy(p)
    q["status"] = "changed"
    q["freeze_record"] = {"x": 1}
    q["confirmation_items"]["K11_compute_cap"]["value"] = 123
    q["confirmation_items"]["K12_cell_list_sha256"]["value"] = "ab"
    q["confirmation_items"]["K20_cost_safety"]["value"] = {"safety_factor": 2}
    assert plan_check.core_sha256(q) == h


def test_core_hash_sensitive_to_core():
    p = plan_check.load_plan()
    q = copy.deepcopy(p)
    q["decisions"]["U1_alpha"] = 0.049
    assert plan_check.core_sha256(q) != plan_check.core_sha256(p)


def test_freeze1_checks_pass_and_detect():
    p = plan_check.load_plan()
    res = plan_check.freeze1_checks(p)
    assert all(res[c]["result"] == "PASS" for c in ("C1", "C2", "C3", "C4", "C5", "C8"))
    q = copy.deepcopy(p)
    q["open_design_issues"] = ["x"]
    q["decisions"]["U2_tau"] = None
    q["decisions"]["U13_t7_mimic"] = True
    r = plan_check.freeze1_checks(q)
    assert r["C8"]["result"] == "FAIL" and r["C1"]["result"] == "FAIL"
    assert r["C2"]["result"] == "FAIL"
