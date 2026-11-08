"""Stage orchestration: S -> selection record -> C -> length record -> V -> verification
record; reproduction (Q17); K11 stop at stage boundaries.

Each stage reads only committed records of earlier stages (C13, C14). Shards are
skipped when already complete, so a stopped stage resumes where it stopped.

r2 (audit): every entry point checks the approval itself (m5); K11 is checked only
when a stage starts (M5); records carry the code tree, lock and the result hashes of
the shards they used (M4); reproduce records V as NOT_APPLICABLE when no length was
selected (M2); `advance` starts V automatically after the committed length record and
`final_record` collects INCOMPLETE_V and final_selection_priority steps 1-7 (m3).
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
    committed_check,
    dumps,
    head_commit,
    load_json,
    seed_int,
    sha256_file,
)

J05 = ALPHAS.index(0.05)
M0 = M_GRID.index(0.0)
# record names and (in production) locations follow the plan's stages.*.record fields:
# experiments/phase8c/v2_4_{selection,length,verification}_record.json (second audit m-5)
RECORD = {
    "S": "v2_4_selection_record.json",
    "C": "v2_4_length_record.json",
    "V": "v2_4_verification_record.json",
}
_CTX = None


def _init(ctx):
    global _CTX
    _CTX = ctx


def _work(args):
    stage, idx, cells, mbl = args
    return str(sh.run_shard(_CTX, stage, idx, cells, mbl))


def guard(ctx):
    """The approval check of every entry point (C9, C10 via pre_execution_validation).
    Tests bypass it only by injecting ctx.guard explicitly."""
    if ctx.guard is None:
        if getattr(ctx, "_validated", False):
            return
        from .validate import validate

        v = validate(outdir=ctx.outdir, record_dir=ctx.record_dir)
        if v["status"] != "READY":
            raise SystemExit("REFUSED: pre_execution_validation is " + v["status"])
        ctx._validated = True  # one validation per process (one CLI command)
    else:
        ctx.guard()


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    sh.atomic_write(path, dumps(obj))
    return path


def record_path(ctx, stage):
    return (ctx.record_dir or ctx.outdir) / RECORD[stage]


DECISION_FIELDS = {
    "S": "per_length[L].admissible, primary, sensitivity, status",
    "C": "selected_length, methods_at_selected_length, per_length[L].status",
    "V": "status",
}


def _decisions(stage, rec):
    if stage == "S":
        return {
            L: {k: r.get(k) for k in ("admissible", "primary", "sensitivity", "status")}
            for L, r in rec["per_length"].items()
        }
    if stage == "C":
        return {
            "selected_length": rec.get("selected_length"),
            "methods_at_selected_length": rec.get("methods_at_selected_length"),
            "per_length": {L: r.get("status") for L, r in rec["per_length"].items()},
        }
    return {"status": rec.get("status")}


def _strip(rec):
    return {k: v for k, v in rec.items() if k != "code_commit"}


def shard_files(ctx, manifest):
    out = []
    for item in manifest:
        jp, ap, mp = sh.shard_paths(ctx, item["stage"], item["shard"])
        out += [jp, mp] + ([ap] if ap.exists() else [])
    return out


def record_problems(ctx, stage, rec, committed=committed_check):
    """A stage record is accepted only if
    - it carries the current hashes;
    - every shard file its manifest names (result, meta, lo05) is committed exactly once
      (follow-up audit N-1);
    - the whole record, code_commit excluded, is byte-identical to a fresh computation
      from those shards (second audit M-1, follow-up audit N-3).
    Earlier records are checked the same way (methods_for -> committed_record)."""
    bad = []
    for key, want in (
        ("plan_sha256", ctx.plan_sha),
        ("cell_list_sha256", ctx.cell_list_sha),
        ("code_tree", ctx.code_tree),
        ("lock_sha256", ctx.lock_sha),
        ("generator_record_sha256", ctx.generator_record_sha),
    ):
        if rec.get(key) != want:
            bad.append(f"{RECORD[stage]}: {key}")
    if bad:
        return bad
    files = shard_files(ctx, rec.get("shards", []))
    not_once = [str(f.relative_to(ctx.outdir)) for f in files if not committed(f, once=True)]
    if not_once:
        return [
            f"{RECORD[stage]}: {len(not_once)} shard files not committed exactly once "
            f"(e.g. {not_once[0]})"
        ]
    key = (stage, dumps(rec))
    cache = ctx.__dict__.setdefault("_verified", {})
    if cache.get(stage) == key:
        return []
    try:
        fresh = COMPUTE[stage](ctx, committed)
    except SystemExit as e:
        return [f"{RECORD[stage]}: cannot be recomputed ({e})"]
    if _decisions(stage, fresh) != _decisions(stage, rec):
        bad.append(
            f"{RECORD[stage]}: decision fields differ from the shards ({DECISION_FIELDS[stage]})"
        )
    elif dumps(_strip(fresh)) != dumps(_strip(rec)):
        bad.append(
            f"{RECORD[stage]}: record differs from a fresh computation (code_commit excluded)"
        )
    if not bad:
        cache[stage] = key
    return bad


def anchor_report(ctx):
    """Read-only. For each stage record present: its SHA-256, the commits that touch it
    and the number of its shard files committed exactly once. Compare with the hashes
    the operator reported to the user; nothing is generated or rewritten."""
    from .common import commit_count, git, is_shallow

    out = {"shallow_clone": is_shallow(), "records": {}}
    for st in ("S", "C", "V"):
        rp = record_path(ctx, st)
        if not rp.exists():
            continue
        rec = load_json(rp)
        files = shard_files(ctx, rec.get("shards", []))
        rel = str(rp.resolve().relative_to(cm_repo()))
        commits = git("log", "--format=%H", "--", rel).stdout.split()
        out["records"][RECORD[st]] = {
            "sha256": sha256_file(rp),
            "commits": commits,
            "shard_files": len(files),
            "shard_files_committed_once": sum(1 for f in files if commit_count(f) == 1),
        }
    return out


def cm_repo():
    from .common import REPO

    return REPO.resolve()


def commit_manifest(ctx, stage):
    """Files a written stage record asks to commit, with SHA-256: the record and the shard
    files it uses. Printed by `run record` and `run next` as the external anchor."""
    rp = record_path(ctx, stage)
    rec = load_json(rp)
    files = [rp] + shard_files(ctx, rec.get("shards", []))
    return [{"path": str(f), "sha256": sha256_file(f)} for f in files]


def committed_record(ctx, stage, committed=committed_check):
    p = record_path(ctx, stage)
    if not p.exists() or not committed(p, once=True):
        raise SystemExit(
            f"REFUSED: {RECORD[stage]} is missing, not committed, or committed more than once"
        )
    rec = load_json(p)
    bad = record_problems(ctx, stage, rec, committed)
    if bad:
        raise SystemExit("REFUSED: " + "; ".join(bad))
    return rec


def selected_length(ctx, committed=committed_check):
    return committed_record(ctx, "C", committed)["selected_length"]


def methods_for(ctx, stage, committed=committed_check):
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


def stage_started(ctx, stage):
    d = ctx.outdir / stage
    return d.exists() and any(d.glob("shard_*"))


def write_incomplete(ctx, stage):
    acc = sh.cpu_accounting(ctx)
    return write_json(
        ctx.outdir / "incomplete_record.json",
        {
            "status": "INCOMPLETE",
            "stopped_before_stage": stage,
            "consumed_cpu_hours": acc["cpu_hours"],
            "damaged_meta_skipped": acc["damaged_meta"],
            "K11": ctx.plan["confirmation_items"]["K11_compute_cap"]["value"],
            "plan_sha256": ctx.plan_sha,
        },
    )


def run_stage(ctx, stage, max_minutes=None, workers=1, committed=committed_check):
    """Runs missing shards of the stage. Returns 'DONE', 'PARTIAL' or 'INCOMPLETE'.
    K11 is checked only before a stage's first shard (stop at stage boundary)."""
    guard(ctx)
    mbl, sel_len = methods_for(ctx, stage, committed)
    if not stage_started(ctx, stage) and k11_exceeded(ctx):
        write_incomplete(ctx, stage)
        return "INCOMPLETE"
    cells = sh.stage_cells(ctx, stage, mbl, sel_len)
    parts = sh.partition(cells)
    todo = [
        (stage, i, p, mbl) for i, p in enumerate(parts) if not sh.shard_done(ctx, stage, i, p, mbl)
    ]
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
    done = all(sh.shard_done(ctx, stage, i, p, mbl) for i, p in enumerate(parts))
    return "DONE" if done else "PARTIAL"


def _stage_results(ctx, stage, mbl, sel_len):
    cells = sh.stage_cells(ctx, stage, mbl, sel_len)
    parts = sh.partition(cells)
    res, lo05 = {}, {}
    manifest = []
    for i, part in enumerate(parts):
        if not sh.shard_done(ctx, stage, i, part, mbl):
            raise SystemExit(f"REFUSED: stage {stage} shard {i} is not complete")
        jp, ap, _ = sh.shard_paths(ctx, stage, i)
        body = load_json(jp)
        manifest.append({"stage": stage, "shard": i, "result_sha256": sha256_file(jp)})
        arr = sh.load_lo05(ap) if "lo05_sha256" in body else None
        off = 0
        for c, r in zip(part, body["cells"], strict=True):
            if r["cell_id"] != c["cell_id"]:
                raise SystemExit("REFUSED: shard content does not match the cell list")
            res[c["cell_id"]] = r
            if arr is not None:
                lo05[c["cell_id"]] = arr[off : off + r["reps"]]
                off += r["reps"]
    ctx._last_manifest = manifest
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
        "code_tree": ctx.code_tree,
        "lock_sha256": ctx.lock_sha,
        "generator_record_sha256": ctx.generator_record_sha,
        "code_commit": head_commit(),
    }


def compute_selection(ctx, committed=committed_check):
    """Pure computation of the selection record from the S shards (no file written)."""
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
        sel = criteria.select(admissible, power, order, reps_sc)
        per_length[str(L)] = {
            **sel,
            "admissible": admissible,
            "size_criterion": crit,
            "c_M_L": cml,
            "ranking_power_size_adjusted": power,
            "scenario_cells_used": len(sc),
            "Z_L_cells": len(z),
        }
    return {
        "record": "selection",
        **_hashes(ctx),
        "per_length": per_length,
        "shards": ctx._last_manifest,
    }


def compute_length(ctx, committed=committed_check):
    """Pure computation of the length record from the C shards and the committed
    selection record."""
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
    manifest = ctx._last_manifest
    return {
        "record": "length",
        **_hashes(ctx),
        "per_length": per_length,
        "selected_length": chosen,
        "methods_at_selected_length": mbl.get(chosen) if chosen else None,
        "status": "LENGTH_SELECTED" if chosen else "NOT_DECIDABLE_AT_THIS_SCALE",
        "selection_record_sha256": sha256_file(record_path(ctx, "S")),
        "shards": manifest,
    }


def compute_verification(ctx, committed=committed_check):
    """Pure computation of the verification record from the V shards and the committed
    length record."""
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
    return {
        "record": "verification",
        **_hashes(ctx),
        "selected_length": L,
        "primary": prim,
        "size_criterion": crit,
        "median_power": med,
        "power_limit": criteria.v_power_limit(u6, reps_v),
        "status": criteria.v_status(crit["pass"], med, u6, reps_v),
        "length_record_sha256": sha256_file(record_path(ctx, "C")),
        "shards": ctx._last_manifest,
    }


COMPUTE = {"S": compute_selection, "C": compute_length, "V": compute_verification}


def write_record(ctx, stage, committed=committed_check):
    """Writes a stage record once. Refused if a committed record already exists (records
    are final, second audit m-3) or if a shard the record uses is not committed
    (second audit m-2: commit the shards first, then the record)."""
    guard(ctx)
    p = record_path(ctx, stage)
    if p.exists() and committed(p):
        raise SystemExit(f"REFUSED: {RECORD[stage]} is already committed; records are final")
    rec = COMPUTE[stage](ctx, committed)
    missing = [
        str(f.relative_to(ctx.outdir))
        for f in shard_files(ctx, rec["shards"])
        if not committed(f, once=True)
    ]
    if missing:
        raise SystemExit(
            f"REFUSED: commit the {len(missing)} shard files first, each exactly once "
            f"(e.g. {missing[0]}), then write {RECORD[stage]}"
        )
    return write_json(p, rec)


def selection_record(ctx, committed=committed_check):
    return write_record(ctx, "S", committed)


def length_record(ctx, committed=committed_check):
    return write_record(ctx, "C", committed)


def verification_record(ctx, committed=committed_check):
    return write_record(ctx, "V", committed)


def reproduction_cells(ctx, cells):
    k = math.ceil(0.1 * len(cells))
    ranked = sorted(cells, key=lambda c: seed_int(f"{ctx.plan_sha}|Q17|{c['cell_id']}"))
    return sorted(ranked[:k], key=lambda c: c["cell_id"])


def reproduce(ctx, committed=committed_check):
    """Q17: recompute a seeded 10% of the S and C cells and every V cell at the selected
    length; compare with the stored shard results (exact equality). Without a selected
    length (NOT_DECIDABLE_AT_THIS_SCALE) V is recorded as NOT_APPLICABLE and S and C
    are still reproduced."""
    guard(ctx)
    if k11_exceeded(ctx):
        write_incomplete(ctx, "R")
        raise SystemExit("REFUSED: K11 exceeded before reproduction (INCOMPLETE)")
    out = {
        "record": "reproduction",
        **_hashes(ctx),
        "stages": {},
        "environment": "same environment unless run from a fresh clone elsewhere",
    }
    stages_ = ["S", "C"]
    if selected_length(ctx, committed) is None:
        out["stages"]["V"] = {"status": "NOT_APPLICABLE (NOT_DECIDABLE_AT_THIS_SCALE)"}
    else:
        stages_.append("V")
    for stage in stages_:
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
    bad = any(v.get("mismatches") for v in out["stages"].values())
    out["status"] = "NOT_REPRODUCED" if bad else "REPRODUCED"
    p = write_json(ctx.outdir / "reproduction_record.json", out)
    cpu = sum(v.get("cpu_seconds", 0.0) for v in out["stages"].values())
    rdir = ctx.outdir / "R"
    k = len(list(rdir.glob("reproduction_*.meta.json"))) if rdir.exists() else 0
    write_json(rdir / f"reproduction_{k:03d}.meta.json", {"cpu_seconds": cpu})  # accumulates
    return p


def _record_state(ctx, stage, committed):
    p = record_path(ctx, stage)
    if not p.exists():
        return "missing"
    return "committed" if committed(p, once=True) else "uncommitted"


def _write_or_ask(ctx, stage, committed):
    try:
        write_record(ctx, stage, committed)
    except SystemExit as e:
        if "commit the" in str(e):
            return f"COMMIT_SHARDS {stage} ({e})"
        raise
    return f"COMMIT {RECORD[stage]}"


def advance(ctx, max_minutes=None, workers=1, committed=committed_check):
    """One step of the fixed order S -> selection record -> C -> length record -> V ->
    verification record -> final record. V starts automatically once the length record
    is committed and names a length (plan: 'mandatory after the C length record
    (auto-started)'). Returns a short state string: COMMIT_SHARDS (commit the stage's
    shard files, then run again), COMMIT <record> (commit the record, then run again),
    a stage status, NOT_DECIDABLE_AT_THIS_SCALE, INCOMPLETE or FINAL."""
    guard(ctx)
    if (ctx.outdir / "incomplete_record.json").exists():
        final_record(ctx, committed)
        return "INCOMPLETE"
    for stage in ("S", "C"):
        st = _record_state(ctx, stage, committed)
        if st == "missing":
            r = run_stage(ctx, stage, max_minutes, workers, committed)
            if r != "DONE":
                if r == "INCOMPLETE":
                    final_record(ctx, committed)
                return f"{stage}_{r}"
            return _write_or_ask(ctx, stage, committed)
        if st == "uncommitted":
            return f"WAITING_FOR_COMMIT {RECORD[stage]}"
    if selected_length(ctx, committed) is None:
        final_record(ctx, committed)
        return "NOT_DECIDABLE_AT_THIS_SCALE"
    st = _record_state(ctx, "V", committed)
    if st == "missing":
        r = run_stage(ctx, "V", max_minutes, workers, committed)
        if r != "DONE":
            if r == "INCOMPLETE":
                final_record(ctx, committed)
            return f"V_{r}"
        return _write_or_ask(ctx, "V", committed)
    if st == "uncommitted":
        return f"WAITING_FOR_COMMIT {RECORD['V']}"
    final_record(ctx, committed)
    return "FINAL"


def _accepted(ctx, stage, committed):
    """The committed, recomputation-checked record; None if absent; 'INVALID' if a record
    file exists but is not accepted (uncommitted, rewritten or inconsistent)."""
    if not record_path(ctx, stage).exists():
        return None
    try:
        return committed_record(ctx, stage, committed)
    except SystemExit:
        return "INVALID"


def final_record(ctx, committed=committed_check):
    """final_selection_priority steps 1-7 and the overall status, from accepted records
    only. A selected length without an accepted verification record is INCOMPLETE_V."""
    dec = ctx.plan["decisions"]
    steps = {"1": {"alpha": dec["U1_alpha"], "m": dec["U3_m"], "format": dec["U4_format"]}}
    recs = {st: _accepted(ctx, st, committed) for st in ("S", "C", "V")}
    invalid = [RECORD[st] for st, r in recs.items() if r == "INVALID"]
    sel, lrec, vrec = (None if r == "INVALID" else r for r in (recs["S"], recs["C"], recs["V"]))
    steps["2"] = (
        {
            L: {"primary": r["primary"], "sensitivity": r["sensitivity"], "status": r["status"]}
            for L, r in sel["per_length"].items()
        }
        if sel
        else "NOT_REACHED"
    )
    length = lrec["selected_length"] if lrec else None
    steps["3"] = (
        {
            "selected_length": length,
            "per_length_status": {L: r["status"] for L, r in lrec["per_length"].items()},
        }
        if lrec
        else "NOT_REACHED"
    )
    steps["4"] = dec["U10_stopping"]
    v_status = vrec["status"] if vrec else None
    if invalid:
        status = "RECORD_NOT_ACCEPTED"
    elif (ctx.outdir / "incomplete_record.json").exists():
        status = "INCOMPLETE"
    elif lrec is None:
        status = "NOT_REACHED_C"
    elif length is None:
        status = "NOT_DECIDABLE_AT_THIS_SCALE"
    elif v_status is None:
        status = "INCOMPLETE_V"
    else:
        status = v_status
    steps["5"] = "NOT_DECIDABLE_AT_THIS_SCALE" if (lrec and length is None) else "NOT_APPLICABLE"
    steps["6"] = v_status if v_status else ("INCOMPLETE_V" if length else "NOT_APPLICABLE")
    steps["7"] = "NOT_APPLICABLE (U16 = A_plus_B)"
    repro = ctx.outdir / "reproduction_record.json"
    rec = {
        "record": "final_status",
        **_hashes(ctx),
        "status": status,
        "records_not_accepted": invalid,
        "final_selection_priority": steps,
        "reproduction": load_json(repro)["status"] if repro.exists() else "NOT_RUN",
        "cpu": sh.cpu_accounting(ctx),
    }
    return write_json(ctx.outdir / "final_status_record.json", rec)
