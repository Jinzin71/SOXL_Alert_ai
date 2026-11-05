"""Stage orchestration: S -> selection record -> C -> length record -> V -> verification
record; reproduction (Q17); K11 stop at stage boundaries.

Each stage reads only committed records of earlier stages (C13, C14). Shards are
skipped when already complete, so a stopped stage resumes where it stopped.
"""

import math
import time
from multiprocessing import get_context

import numpy as np

from . import criteria
from . import shards as sh
from .common import (
    ALPHAS,
    M_GRID,
    dumps,
    head_commit,
    is_committed,
    load_json,
    seed_int,
    sha256_file,
)

J05 = ALPHAS.index(0.05)
M0 = M_GRID.index(0.0)
RECORD = {"S": "selection_record.json", "C": "length_record.json", "V": "verification_record.json"}
_CTX = None


def _init(ctx):
    global _CTX
    _CTX = ctx


def _work(args):
    stage, idx, cells, mbl = args
    return str(sh.run_shard(_CTX, stage, idx, cells, mbl))


def record_path(ctx, stage):
    return ctx.outdir / RECORD[stage]


def committed_record(ctx, stage, committed=is_committed):
    p = record_path(ctx, stage)
    if not p.exists() or not committed(p):
        raise SystemExit(f"REFUSED: the {RECORD[stage]} record is missing or not committed")
    rec = load_json(p)
    if rec.get("plan_sha256") != ctx.plan_sha or rec.get("cell_list_sha256") != ctx.cell_list_sha:
        raise SystemExit(f"REFUSED: {RECORD[stage]} carries other plan or cell-list hashes")
    return rec


def methods_for(ctx, stage, committed=is_committed):
    """S: all K9 methods; C: per length from the committed selection record; V: the
    selected length and its methods from the committed length record only (C14)."""
    if stage == "S":
        return {L: ctx.methods for L in ctx.plan["cells"]["lengths"]}, None
    sel = committed_record(ctx, "S", committed)
    mbl = {}
    for L, r in sel["per_length"].items():
        ms = [m for m in (r["primary"], r["sensitivity"]) if m]
        if ms:
            mbl[int(L)] = ms
    if stage == "C":
        return mbl, None
    lrec = committed_record(ctx, "C", committed)
    L = lrec["selected_length"]
    if L is None:
        raise SystemExit(
            "REFUSED: no selected length (NOT_DECIDABLE_AT_THIS_SCALE); V does not run"
        )
    return {L: lrec["methods_at_selected_length"]}, L


def k11_exceeded(ctx):
    cap = ctx.plan["confirmation_items"]["K11_compute_cap"]["value"]
    return sh.consumed_cpu_hours(ctx) > cap


def write_incomplete(ctx, stage):
    p = ctx.outdir / "incomplete_record.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(
        dumps(
            {
                "status": "INCOMPLETE",
                "stopped_before_stage": stage,
                "consumed_cpu_hours": sh.consumed_cpu_hours(ctx),
                "K11": ctx.plan["confirmation_items"]["K11_compute_cap"]["value"],
                "plan_sha256": ctx.plan_sha,
            }
        )
    )
    return p


def run_stage(ctx, stage, max_minutes=None, workers=1, committed=is_committed):
    """Runs missing shards of the stage. Returns 'DONE', 'PARTIAL' or 'INCOMPLETE'."""
    if k11_exceeded(ctx):
        write_incomplete(ctx, stage)
        return "INCOMPLETE"
    mbl, sel_len = methods_for(ctx, stage, committed)
    cells = sh.stage_cells(ctx, stage, mbl, sel_len)
    parts = sh.partition(cells)
    todo = [(stage, i, p, mbl) for i, p in enumerate(parts) if not sh.shard_done(ctx, stage, i)]
    t0 = time.monotonic()
    if workers > 1 and todo:
        with get_context("fork").Pool(workers, initializer=_init, initargs=(ctx,)) as pool:
            it = pool.imap(_work, todo)
            for _ in it:
                if max_minutes is not None and (time.monotonic() - t0) / 60 > max_minutes:
                    pool.terminate()
                    break
    else:
        _init(ctx)
        for job in todo:
            if max_minutes is not None and (time.monotonic() - t0) / 60 > max_minutes:
                break
            _work(job)
    done = all(sh.shard_done(ctx, stage, i) for i in range(len(parts)))
    return "DONE" if done else "PARTIAL"


def _stage_results(ctx, stage, mbl, sel_len):
    cells = sh.stage_cells(ctx, stage, mbl, sel_len)
    parts = sh.partition(cells)
    res, lo05 = {}, {}
    for i, part in enumerate(parts):
        if not sh.shard_done(ctx, stage, i):
            raise SystemExit(f"REFUSED: stage {stage} shard {i} is not complete")
        jp, ap, _ = sh.shard_paths(ctx, stage, i)
        body = load_json(jp)
        arr = sh.load_lo05(ap) if "lo05_sha256" in body else None
        off = 0
        for c, r in zip(part, body["cells"], strict=True):
            if r["cell_id"] != c["cell_id"]:
                raise SystemExit("REFUSED: shard content does not match the cell list")
            res[c["cell_id"]] = r
            if arr is not None:
                lo05[c["cell_id"]] = arr[off : off + r["reps"]]
                off += r["reps"]
    return cells, res, lo05


def _null_input(cells_z, res, method):
    out = []
    for c in cells_z:
        r = res[c["cell_id"]]
        j = r["methods"].index(method)
        out.append(
            {
                "cell_id": c["cell_id"],
                "pass": r["pass"][j][J05][M0],
                "failed": r["failed"][j],
                "reps": r["reps"],
            }
        )
    return out


def _consts(ctx):
    dec = ctx.plan["decisions"]
    return dec["U1_alpha"], dec["U2_tau"], dec["U17_gamma"], dec["U3_m"], dec["U6_power_target"]


def _hashes(ctx):
    return {
        "plan_sha256": ctx.plan_sha,
        "cell_list_sha256": ctx.cell_list_sha,
        "code_commit": head_commit(),
    }


def selection_record(ctx):
    alpha, tau, gamma, m, _ = _consts(ctx)
    mbl, _ = methods_for(ctx, "S")
    cells, res, lo05 = _stage_results(ctx, "S", mbl, None)
    reps_sc = ctx.plan["confirmation_items"]["K5_replicates"]["value"]["S_scenario"]
    order = ctx.methods
    per_length = {}
    for L in ctx.plan["cells"]["lengths"]:
        z = [c for c in cells if c["length"] == L and c["block"] == "Z"]
        sc = [c for c in cells if c["length"] == L and c["in_scenario_set"]]
        crit, cml, power = {}, {}, {}
        for j, meth in enumerate(order):
            crit[meth] = criteria.size_criterion(_null_input(z, res, meth), alpha, tau, gamma)
            vals = np.concatenate([lo05[c["cell_id"]][:, j].astype(float) - m for c in z])
            cml[meth] = criteria.size_adjusted_threshold(vals, alpha)
            rates = []
            for c in sc:
                v = lo05[c["cell_id"]][:, j].astype(float) - m
                rates.append(float(np.mean(np.where(np.isfinite(v), v > cml[meth], False))))
            power[meth] = criteria.aggregate_median(rates) if rates else 0.0
        admissible = [meth for meth in order if crit[meth]["pass"]]
        s = criteria.select(admissible, power, order, reps_sc)
        per_length[str(L)] = {
            **s,
            "admissible": admissible,
            "size_criterion": crit,
            "c_M_L": cml,
            "ranking_power_size_adjusted": power,
            "scenario_cells_used": len(sc),
            "Z_L_cells": len(z),
        }
    rec = {"record": "selection", **_hashes(ctx), "per_length": per_length}
    p = record_path(ctx, "S")
    p.write_bytes(dumps(rec))
    return p


def length_record(ctx, committed=is_committed):
    alpha, tau, gamma, m, u6 = _consts(ctx)
    level = ctx.plan["decisions"]["U16_B_bound_level"]
    mbl, _ = methods_for(ctx, "C", committed)
    cells, res, _ = _stage_results(ctx, "C", mbl, None)
    per_length, sel = {}, {}
    for L in ctx.plan["cells"]["lengths"]:
        if L not in mbl:
            per_length[str(L)] = {"status": "NO_METHOD", "size_pass": False, "median_wilson": None}
            continue
        prim = mbl[L][0]
        z = [c for c in cells if c["length"] == L and c["block"] == "Z"]
        crit = criteria.size_criterion(_null_input(z, res, prim), alpha, tau, gamma)
        wl = []
        for c in cells:
            if c["length"] == L and c["in_scenario_set"]:
                r = res[c["cell_id"]]
                j = r["methods"].index(prim)
                p_hat = criteria.power_rate(r["pass"][j][J05][M0], r["reps"])
                wl.append(criteria.wilson_lower(p_hat, r["reps"], level))
        med = criteria.aggregate_median(wl) if wl else None
        st = "SIZE_CONFIRMED" if crit["pass"] else "NO_METHOD"
        per_length[str(L)] = {
            "status": st,
            "primary": prim,
            "size_criterion": crit,
            "size_pass": crit["pass"],
            "median_wilson": med,
        }
        sel[L] = per_length[str(L)]
    chosen = criteria.choose_length(sel, u6)
    rec = {
        "record": "length",
        **_hashes(ctx),
        "per_length": per_length,
        "selected_length": chosen,
        "methods_at_selected_length": mbl.get(chosen) if chosen else None,
        "status": "LENGTH_SELECTED" if chosen else "NOT_DECIDABLE_AT_THIS_SCALE",
        "selection_record_sha256": sha256_file(record_path(ctx, "S")),
    }
    p = record_path(ctx, "C")
    p.write_bytes(dumps(rec))
    return p


def verification_record(ctx, committed=is_committed):
    alpha, tau, gamma, m, u6 = _consts(ctx)
    reps_v = ctx.plan["confirmation_items"]["K5_replicates"]["value"]["V_power"]
    mbl, L = methods_for(ctx, "V", committed)
    cells, res, _ = _stage_results(ctx, "V", mbl, L)
    prim = mbl[L][0]
    z = [c for c in cells if c["block"] == "Z"]
    crit = criteria.size_criterion(_null_input(z, res, prim), alpha, tau, gamma)
    pw = []
    for c in cells:
        if c["in_scenario_set"]:
            r = res[c["cell_id"]]
            j = r["methods"].index(prim)
            pw.append(criteria.power_rate(r["pass"][j][J05][M0], r["reps"]))
    med = criteria.aggregate_median(pw)
    status = criteria.v_status(crit["pass"], med, u6, reps_v)
    rec = {
        "record": "verification",
        **_hashes(ctx),
        "selected_length": L,
        "primary": prim,
        "size_criterion": crit,
        "median_power": med,
        "power_limit": criteria.v_power_limit(u6, reps_v),
        "status": status,
        "length_record_sha256": sha256_file(record_path(ctx, "C")),
    }
    p = record_path(ctx, "V")
    p.write_bytes(dumps(rec))
    return p


def reproduction_cells(ctx, cells):
    k = math.ceil(0.1 * len(cells))
    ranked = sorted(cells, key=lambda c: seed_int(f"{ctx.plan_sha}|Q17|{c['cell_id']}"))
    return sorted(ranked[:k], key=lambda c: c["cell_id"])


def reproduce(ctx, committed=is_committed):
    """Q17: recompute a seeded 10% of the S and C cells and every V cell; compare with
    the stored shard results (exact equality of the per-cell result objects)."""
    out = {"record": "reproduction", **_hashes(ctx), "stages": {}}
    for stage in ("S", "C", "V"):
        mbl, L = methods_for(ctx, stage, committed)
        cells, res, lo05 = _stage_results(ctx, stage, mbl, L)
        chosen = cells if stage == "V" else reproduction_cells(ctx, cells)
        mismatch = []
        t0 = time.process_time()
        for c in chosen:
            methods = ctx.methods if stage == "S" else mbl[c["length"]]
            r, lo = sh.run_cell(ctx, c, stage, methods, sh.cell_truth(c, ctx.truth))
            same = r == res[c["cell_id"]]
            if lo is not None:
                same = same and np.array_equal(lo, lo05[c["cell_id"]], equal_nan=True)
            if not same:
                mismatch.append(c["cell_id"])
        out["stages"][stage] = {
            "cells_recomputed": len(chosen),
            "mismatches": mismatch,
            "cpu_seconds": time.process_time() - t0,
        }
    out["status"] = (
        "REPRODUCED"
        if not any(v["mismatches"] for v in out["stages"].values())
        else ("NOT_REPRODUCED")
    )
    p = ctx.outdir / "reproduction_record.json"
    p.write_bytes(dumps(out))
    (ctx.outdir / "R").mkdir(parents=True, exist_ok=True)
    cpu = sum(v["cpu_seconds"] for v in out["stages"].values())
    (ctx.outdir / "R" / "reproduction.meta.json").write_bytes(dumps({"cpu_seconds": cpu}))
    return p
