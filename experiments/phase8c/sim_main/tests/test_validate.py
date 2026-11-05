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
    ok13, ok15 = V.c13_c15(tmp_path, "p", "c")
    assert ok13["result"] == "PASS" and ok15["result"] == "PASS"
    (tmp_path / "length_record.json").write_bytes(cm.dumps({"plan_sha256": "p"}))
    bad13, _ = V.c13_c15(tmp_path, "p", "c")
    assert bad13["result"] == "FAIL"
    (tmp_path / "S").mkdir()
    (tmp_path / "S" / "shard_00000.json").write_bytes(
        cm.dumps({"plan_sha256": "other", "cell_list_sha256": "c"})
    )
    _, bad15 = V.c13_c15(tmp_path, "p", "c")
    assert bad15["result"] == "FAIL"


def test_static_isolation():
    assert V.c16()["result"] == "PASS"


def test_c14_binding():
    assert V.c14()["result"] == "PASS"
