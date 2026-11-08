"""Stage C/V reporting (plan 'reporting'): sizes, powers, coverage, FAILED shares,
SE_win and effective sample size, aggregations (median decides; worst case and K14
groups side by side), the report-only alpha x m x format grid, D3 naive skill and
STRUCTURALLY_UNREACHABLE counts. Report only: nothing here feeds a decision.
"""

import math
import statistics

from .common import ALPHAS, M_GRID, committed_check
from .stages import _stage_results, guard, methods_for, write_json


def _rate(r, j, ia, im):
    return r["pass"][j][ia][im] / r["reps"]


def cell_rows(cells, res):
    rows = []
    for c in cells:
        r = res[c["cell_id"]]
        reps = r["reps"]
        mean = r["sum_dbar"] / reps
        var = max(r["sum_dbar2"] / reps - mean * mean, 0.0) * reps / max(reps - 1, 1)
        naive = r["sum_var_dbar_naive"] / reps
        row = {
            "cell_id": c["cell_id"],
            "role": c["role"],
            "block": c["block"],
            "measured_SE_win": math.sqrt(var),
            "ESS_ratio": (naive / var) if var > 0 else None,
            "methods": {},
        }
        for j, m in enumerate(r["methods"]):
            fail = r["failed"][j] / reps
            p05 = _rate(r, j, ALPHAS.index(0.05), M_GRID.index(0.0))
            row["methods"][m] = {
                "size_or_power": p05 + (fail if c["block"] == "Z" else 0.0),
                "coverage": r["coverage"][j] / reps,
                "failed_share": fail,
                "grid_a_pass": [
                    [_rate(r, j, ia, im) for im in range(len(M_GRID))] for ia in range(len(ALPHAS))
                ],
                "grid_b_fail": [r["fail_b"][j][ia] / reps for ia in range(len(ALPHAS))],
                "pass_and_naive_skill_le_0": r["pass_and_naive_skill_le_0"][j] / reps,
                "mc_se": math.sqrt(max(p05 * (1 - p05), 0.0) / reps),
            }
        rows.append(row)
    return rows


def aggregations(cells, rows, method):
    by = {r["cell_id"]: r for r in rows}
    sc = [c for c in cells if c["in_scenario_set"]]
    vals = [by[c["cell_id"]]["methods"][method]["size_or_power"] for c in sc]
    out = {
        "median (decides, U9)": statistics.median(vals) if vals else None,
        "worst_case (biased downward by Monte Carlo noise)": min(vals) if vals else None,
        "K14_groups": {},
    }
    for key in ("information", "process_family", "degradation"):
        groups = {}
        for c in sc:
            groups.setdefault(c["groups"][key], []).append(
                by[c["cell_id"]]["methods"][method]["size_or_power"]
            )
        out["K14_groups"][key] = {g: statistics.median(v) for g, v in sorted(groups.items())}
    eff = {}
    for c in cells:
        if c["block"] == "PW":
            eff.setdefault(c["target"], []).append(
                by[c["cell_id"]]["methods"][method]["size_or_power"]
            )
    out["power_median_by_effect_reachable"] = {
        k: statistics.median(v) for k, v in sorted(eff.items())
    }
    return out


def unreachable_counts(all_cells, length):
    u = [c for c in all_cells if c["length"] == length and c["generator_status"] != "OK"]
    out = {}
    for key in ("block", "family", "target", "degradation", "process"):
        cnt = {}
        for c in u:
            cnt[c[key]] = cnt.get(c[key], 0) + 1
        out[key] = dict(sorted(cnt.items()))
    out["total"] = len(u)
    return out


def stage_report(ctx, stage, committed=committed_check):
    guard(ctx)
    mbl, L = methods_for(ctx, stage, committed)
    cells, res, _ = _stage_results(ctx, stage, mbl, L)
    rep = {"report": f"stage {stage} (report only)", "plan_sha256": ctx.plan_sha, "lengths": {}}
    for length in sorted({c["length"] for c in cells}):
        cl = [c for c in cells if c["length"] == length]
        rows = cell_rows(cl, res)
        rep["lengths"][str(length)] = {
            "methods": mbl[length],
            "aggregations": {m: aggregations(cl, rows, m) for m in mbl[length]},
            "structurally_unreachable": unreachable_counts(ctx.cells, length),
            "cells": rows,
        }
    return write_json(ctx.outdir / f"report_{stage}.json", rep)
