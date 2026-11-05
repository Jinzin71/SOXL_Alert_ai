"""Validation pieces that need no git and no plan cell: entry lookup, record order,
shard hashes, static data/network isolation."""

from experiments.phase8c.sim_main import common as cm
from experiments.phase8c.sim_main import validate as V


def test_execution_entry_lookup():
    ap = {"entries": [{"item": "SIM-v2.4-G", "decision": "approved"}]}
    assert V.execution_entry("abc", ap) is None
    ap["entries"].append(
        {"item": "SIM-v2.4-execution", "decision": "approved", "plan_final_sha256": "abc"}
    )
    assert V.execution_entry("abc", ap) is not None and V.execution_entry("xyz", ap) is None


def test_record_order_and_shard_hashes(tmp_path):
    yes = lambda p: True  # noqa: E731
    assert V.c13(tmp_path, "p", "c", committed=yes)["result"] == "PASS"
    (tmp_path / "length_record.json").write_bytes(
        cm.dumps({"plan_sha256": "p", "cell_list_sha256": "c"})
    )
    assert V.c13(tmp_path, "p", "c", committed=yes)["result"] == "FAIL"  # order
    (tmp_path / "S").mkdir()
    (tmp_path / "S" / "shard_00000.json").write_bytes(
        cm.dumps({"plan_sha256": "other", "cell_list_sha256": "c", "stage": "S", "cells": []})
    )
    (tmp_path / "S" / "shard_00000.meta.json").write_bytes(cm.dumps({"cpu_seconds": 1.0}))
    plan = {
        "confirmation_items": {
            "K6_bootstrap_reps": {"value": {"S": 1}},
            "K9_methods": {"value": ["DM_NW5"]},
        }
    }
    bad = V.c15(tmp_path, plan, "p", "c", {}, "")
    assert bad["result"] == "FAIL" and "meta" not in bad["reason"]


def test_static_isolation():
    assert V.c16()["result"] == "PASS"


def test_c14_binding():
    assert V.c14()["result"] == "PASS"


def test_code_imports_inside_the_approved_set():
    # every import of sim_main, exact_truth and generator code (tests excluded) is allowed
    assert V.import_violations() == []
