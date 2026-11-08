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
  anchors                          read-only: each stage record's SHA-256 and the commits
                                   that touch it, for comparison with the hashes the
                                   operator reported to the user (external anchors)

After a record is written (`record`, or `next` answering COMMIT <record>) the files to
commit are printed with their SHA-256 (COMMIT_FILES). The operator commits them once and
reports the commit hash and the record SHA-256 to the user, who keeps them outside the
repository (execution package, section 8).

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


def format_commit_files(entries):
    """COMMIT_FILES block: one 'sha256  path' line per file, the record first."""
    lines = [
        "COMMIT_FILES (commit each exactly once; then report to the user the commit hash "
        "and the first line's SHA-256)"
    ]
    lines += [f"{e['sha256']}  {e['path']}" for e in entries]
    return "\n".join(lines)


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
        "command",
        choices=["validate", "stage", "record", "report", "reproduce", "next", "final", "anchors"],
    )
    ap.add_argument("stage", nargs="?", choices=["S", "C", "V"])
    ap.add_argument("--max-minutes", type=float, default=None)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    if a.command == "anchors":
        from . import stages

        print(json.dumps(stages.anchor_report(build_context()), indent=1))
        return 0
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
        print(format_commit_files(stages.commit_manifest(ctx, a.stage)))
    elif a.command == "report":
        from .report import stage_report

        print("REPORT", stage_report(ctx, a.stage))
    elif a.command == "next":
        res = stages.advance(ctx, a.max_minutes, a.workers)
        print("NEXT", res)
        for st, name in stages.RECORD.items():
            if res == f"COMMIT {name}":
                print(format_commit_files(stages.commit_manifest(ctx, st)))
    elif a.command == "final":
        print("FINAL", stages.final_record(ctx))
    else:
        print("REPRODUCTION", stages.reproduce(ctx))
    return 0


if __name__ == "__main__":
    sys.exit(main())
