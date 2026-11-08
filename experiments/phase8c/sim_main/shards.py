"""Stage shards: deterministic per (stage, cell, replicate); resumable; commit-able files.

A shard is a fixed chunk of the stage's ordered cell list. Its result file holds
integer decision counts per method (and, in S, the replicates' L_0.05 as a gzip'd
float32 .npy for c_M,L and size-adjusted ranking). Results depend only on the plan
hash, stage, cell and replicate index, so a resumed run equals a one-shot run. CPU
time goes to a separate .meta.json (not part of the result bytes).

r2 (audit M1, M4, m6): every file is written to a temporary file and moved into place
with os.replace; a damaged or partial file counts as "not done"; each shard records
the code tree and lock hashes, and an existing complete shard produced by other code,
lock, methods or B is refused instead of being reused or silently recomputed.
"""

import gzip
import io
import os
import time
from dataclasses import dataclass, field

import numpy as np

from . import criteria
from .common import ALPHAS, M_GRID, dumps, load_json, replicate_seed, sha256_bytes
from .generation import Tables, generate, spec_for

CHUNK_CELLS = 8
REP_BATCH = 250


@dataclass
class Context:
    plan: dict
    plan_sha: str
    cells: list
    truth: dict
    tables: Tables
    outdir: object  # pathlib.Path
    cell_list_sha: str
    code_tree: dict = field(default_factory=dict)
    lock_sha: str = ""
    guard: object = None  # None: stages validate the approval themselves (audit m5)
    record_dir: object = None  # stage records; None = outdir (production: experiments/phase8c)
    generator_record_sha: str = ""

    @property
    def methods(self):
        return self.plan["confirmation_items"]["K9_methods"]["value"]

    def B(self, stage):
        return self.plan["confirmation_items"]["K6_bootstrap_reps"]["value"][stage]


def cell_truth(cell, truth):
    """Reporting only (coverage of TRUE dB); never an input of a method or decision."""
    block, pid, info, fam, target, d, n = cell["cell_id"].split("|")
    probs = truth["problems"]
    if block == "Z" and "-" in fam:
        a, b = fam.split("-")
        return (
            probs[f"D0|{pid}|{b}|0.001"]["truth_base"] - probs[f"D0|{pid}|{a}|0.001"]["truth_base"]
        )
    if fam == "none" and target == "0":
        return probs[f"H0EQ_D2|{pid}|{n}"]["truth_base"] if d == "D2" else 0.0
    if block == "D3":
        return probs[f"D3|{pid}"]["truth_base"]
    if pid == "X06":
        return probs["X06"]["truth_base"]
    if block == "SX":
        return probs[f"SX|{pid}|{fam}|{target}"]["truth_base"]
    if d == "D0":
        return probs[f"D0|{pid}|{fam}|{target}"]["truth_base"]
    return probs[f"{d}|{pid}|{fam}|{target}|{n}"]["truth_base"]


def stage_cells(ctx, stage, methods_by_length, selected_length=None):
    out = []
    for c in ctx.cells:
        if stage not in c["stages"] or c["generator_status"] != "OK":
            continue
        if stage != "S" and not methods_by_length.get(c["length"]):
            continue
        if stage == "V" and c["length"] != selected_length:
            continue
        out.append(c)
    return out


def partition(cells):
    return [cells[i : i + CHUNK_CELLS] for i in range(0, len(cells), CHUNK_CELLS)]


def run_cell(ctx, cell, stage, methods, coverage_truth):
    from .methods import run_methods

    spec = spec_for(cell, ctx.truth["problems"])
    reps_total = cell["reps_per_stage"][stage]
    B = ctx.B(stage)
    nm = len(methods)
    pass_cnt = np.zeros((nm, len(ALPHAS), len(M_GRID)), dtype=np.int64)
    failb = np.zeros((nm, len(ALPHAS)), dtype=np.int64)
    failed = np.zeros(nm, dtype=np.int64)
    cover = np.zeros(nm, dtype=np.int64)
    pass_skill = np.zeros(nm, dtype=np.int64)
    sums = [0.0, 0.0, 0.0]
    lo05_all = []
    j05 = ALPHAS.index(0.05)
    for start in range(0, reps_total, REP_BATCH):
        reps = list(range(start, min(reps_total, start + REP_BATCH)))
        d, skill_le_0 = generate(spec, ctx.tables, ctx.plan_sha, stage, reps)
        seeds = [replicate_seed(ctx.plan_sha, stage, cell["cell_id"], r) for r in reps]
        lo, hi, fl = run_methods(d, methods, B, seeds)
        failed += fl.sum(axis=0)
        for ia in range(len(ALPHAS)):
            for im, m in enumerate(M_GRID):
                pass_cnt[:, ia, im] += (criteria.a_binary(lo[:, :, ia], m) & ~fl).sum(axis=0)
            failb[:, ia] += ((hi[:, :, ia] <= 0) & ~fl).sum(axis=0)
        p05 = criteria.a_binary(lo[:, :, j05], 0.0) & ~fl
        pass_skill += (p05 & skill_le_0[:, None]).sum(axis=0)
        cover += coverage_counts(lo[:, :, 0], hi[:, :, 0], fl, coverage_truth)
        dbar = d.mean(axis=1)
        finite = np.isfinite(dbar)
        sums[0] += float(dbar[finite].sum())
        sums[1] += float((dbar[finite] ** 2).sum())
        sums[2] += float((d[finite].var(axis=1, ddof=1) / d.shape[1]).sum())
        if stage == "S":
            lo05_all.append(lo[:, :, j05].astype(np.float32))
    res = {
        "cell_id": cell["cell_id"],
        "stage": stage,
        "reps": reps_total,
        "methods": methods,
        "B": B,
        "failed": failed.tolist(),
        "pass": pass_cnt.tolist(),
        "fail_b": failb.tolist(),
        "coverage": cover.tolist(),
        "pass_and_naive_skill_le_0": pass_skill.tolist(),
        "sum_dbar": sums[0],
        "sum_dbar2": sums[1],
        "sum_var_dbar_naive": sums[2],
    }
    lo05 = np.concatenate(lo05_all) if lo05_all else None
    return res, lo05


def coverage_counts(lo025, hi025, failed, truth_value):
    """Reporting: replicates whose coverage interval (alpha = 0.05) contains TRUE dB."""
    return ((lo025 <= truth_value) & (truth_value <= hi025) & ~failed).sum(axis=0)


def shard_paths(ctx, stage, idx):
    base = ctx.outdir / stage / f"shard_{idx:05d}"
    return (
        base.with_suffix(".json"),
        base.with_suffix(".lo05.npy.gz"),
        base.with_suffix(".meta.json"),
    )


def npy_gz(arr):
    buf = io.BytesIO()
    np.save(buf, arr, allow_pickle=False)
    return gzip.compress(buf.getvalue(), mtime=0)


def atomic_write(path, data):
    """Write to a temporary file in the same directory, then os.replace (atomic on POSIX)."""
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def provenance(ctx):
    return {"code_tree": ctx.code_tree, "lock_sha256": ctx.lock_sha}


def run_shard(ctx, stage, idx, cells, methods_by_length):
    t0 = time.process_time()
    results, arrays = [], []
    for c in cells:
        methods = ctx.methods if stage == "S" else methods_by_length[c["length"]]
        res, lo05 = run_cell(ctx, c, stage, methods, cell_truth(c, ctx.truth))
        results.append(res)
        if lo05 is not None:
            arrays.append(lo05)
    body = {
        "plan_sha256": ctx.plan_sha,
        "cell_list_sha256": ctx.cell_list_sha,
        **provenance(ctx),
        "stage": stage,
        "shard": idx,
        "cells": results,
    }
    jp, ap, mp = shard_paths(ctx, stage, idx)
    jp.parent.mkdir(parents=True, exist_ok=True)
    if arrays:
        arr = npy_gz(np.concatenate(arrays))
        atomic_write(ap, arr)
        body["lo05_sha256"] = sha256_bytes(arr)
    data = dumps(body)
    atomic_write(jp, data)
    atomic_write(
        mp, dumps({"cpu_seconds": time.process_time() - t0, "result_sha256": sha256_bytes(data)})
    )
    return jp


def _read(path):
    try:
        return load_json(path)
    except (OSError, ValueError):
        return None


def shard_state(ctx, stage, idx, cells=None, methods_by_length=None):
    """'missing', 'damaged' (partial or inconsistent files: recompute) or 'done'.
    A complete shard produced under another plan, cell list, code tree, lock, method
    list or B raises SystemExit (no change after outputs, C15)."""
    jp, ap, mp = shard_paths(ctx, stage, idx)
    if not jp.exists() and not mp.exists():
        return "missing"
    meta, body = _read(mp), _read(jp)
    if meta is None or body is None or not isinstance(meta.get("cpu_seconds"), (int, float)):
        return "damaged"
    if meta.get("result_sha256") != sha256_bytes(jp.read_bytes()):
        return "damaged"
    if "lo05_sha256" in body and (
        not ap.exists() or sha256_bytes(ap.read_bytes()) != body["lo05_sha256"]
    ):
        return "damaged"
    for key, want in (
        ("plan_sha256", ctx.plan_sha),
        ("cell_list_sha256", ctx.cell_list_sha),
        ("code_tree", ctx.code_tree),
        ("lock_sha256", ctx.lock_sha),
    ):
        if body.get(key) != want:
            raise SystemExit(f"REFUSED: {jp.name} was produced with another {key} (C15)")
    if cells is not None:
        got = [(r["cell_id"], r["methods"], r["B"]) for r in body["cells"]]
        want = [
            (
                c["cell_id"],
                ctx.methods if stage == "S" else methods_by_length[c["length"]],
                ctx.B(stage),
            )
            for c in cells
        ]
        if got != want:
            raise SystemExit(f"REFUSED: {jp.name} holds other cells, methods or B (C15)")
    return "done"


def shard_done(ctx, stage, idx, cells=None, methods_by_length=None):
    return shard_state(ctx, stage, idx, cells, methods_by_length) == "done"


def cpu_accounting(ctx):
    """CPU hours of all readable .meta.json files; damaged ones are skipped and counted."""
    total, damaged = 0.0, []
    for stage in ("S", "C", "V", "R"):
        d = ctx.outdir / stage
        if d.exists():
            for mp in sorted(d.glob("*.meta.json")):
                meta = _read(mp)
                if meta is None or not isinstance(meta.get("cpu_seconds"), (int, float)):
                    damaged.append(str(mp.relative_to(ctx.outdir)))
                    continue
                total += meta["cpu_seconds"]
    return {"cpu_hours": total / 3600.0, "damaged_meta": damaged}


def consumed_cpu_hours(ctx):
    return cpu_accounting(ctx)["cpu_hours"]


def load_lo05(path):
    return np.load(io.BytesIO(gzip.decompress(path.read_bytes())), allow_pickle=False)
