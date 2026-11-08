"""Entry point of the P8C-SIM-v2.4 main execution.

  validate                         pre_execution_validation (no cell is generated)
  stage S|C|V [--max-minutes M] [--workers W]
  record S|C|V                     build the selection / length / verification record
  report C|V                       report-only tables
  reproduce                        Q17 reproduction
  next [--max-minutes M] [--workers W]
                                   one step of S -> record -> C -> record -> V (started
                                   automatically after the committed length record) ->
                                   record -> final status record
  final                            final status record (INCOMPLETE_V, steps 1-7)

Every command except validate refuses before generating or computing any cell unless
validate() returns READY, i.e. the user's SIM-v2.4-execution entry exists and matches
plan_final, the cell list, the code tree and the lock (C9, C10). Stage changes go only
through committed records (C13, C14). K11 overrun stops at a stage boundary (INCOMPLETE).
"""

import argparse
import json
import sys

from ..generator import cells as gcells
from . import common as cm
from .generation import Tables
from .shards import Context
from .validate import validate


def build_context(outdir=cm.RESULTS):
    plan_bytes = cm.PLAN.read_bytes()
    plan = json.loads(plan_bytes)
    truth = cm.load_json(cm.TRUTH_TABLE)
    cells_bytes = cm.CELL_LIST.read_bytes()
    a_values = {k: v["a_base"] for k, v in truth["a"].items()}
    tables = Tables(gcells.processes(plan), a_values)
    return Context(
        plan=plan,
        plan_sha=cm.sha256_bytes(plan_bytes),
        cells=json.loads(cells_bytes),
        truth=truth,
        tables=tables,
        outdir=outdir,
        cell_list_sha=cm.sha256_bytes(cells_bytes),
        code_tree=cm.code_tree(),
        lock_sha=cm.sha256_file(cm.LOCK),
        record_dir=cm.PHASE,
        generator_record_sha=cm.sha256_file(cm.GEN_RECORD),
    )


def require_ready():
    v = validate(record_dir=cm.PHASE)
    if v["status"] != "READY":
        failing = {k: c["result"] for k, c in v["checks"].items() if c["result"] != "PASS"}
        raise SystemExit(
            "REFUSED: pre_execution_validation is " + v["status"] + " " + json.dumps(failing)
        )
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "command", choices=["validate", "stage", "record", "report", "reproduce", "next", "final"]
    )
    ap.add_argument("stage", nargs="?", choices=["S", "C", "V"])
    ap.add_argument("--max-minutes", type=float, default=None)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    if a.command == "validate":
        v = validate()
        print(json.dumps(v, indent=1))
        return 0 if v["status"] != "NOT_READY" else 1
    require_ready()
    from . import stages

    ctx = build_context()
    if a.command == "stage":
        print("STAGE", a.stage, stages.run_stage(ctx, a.stage, a.max_minutes, a.workers))
    elif a.command == "record":
        builder = {
            "S": stages.selection_record,
            "C": stages.length_record,
            "V": stages.verification_record,
        }[a.stage]
        print("RECORD", builder(ctx))
    elif a.command == "report":
        from .report import stage_report

        print("REPORT", stage_report(ctx, a.stage))
    elif a.command == "next":
        print("NEXT", stages.advance(ctx, a.max_minutes, a.workers))
    elif a.command == "final":
        print("FINAL", stages.final_record(ctx))
    else:
        print("REPRODUCTION", stages.reproduce(ctx))
    return 0


if __name__ == "__main__":
    sys.exit(main())
