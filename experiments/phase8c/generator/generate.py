"""Generator stage G of P8C-SIM-v2.4 (approval SIM-v2.4-G, bound to plan_core_sha256).

Deterministic outputs: cell list (K12 candidate) and truth/strength table, with
convergence, monotonicity and reachability records; Monte Carlo cross-check of the
plan's pre-specified cells (mean of g, no y). Uses no y, d, SE_win, uncertainty
method or decision function; not OCRC (plan field 'ocrc').

  tables <outdir>   write v2_4_cell_list.json and v2_4_truth_table.json into outdir
  check             cross-check, stop conditions and generator record (reads tables)
"""

import hashlib
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.stats import chi2, norm

from ..exact_truth.kernels import Exact, Grid
from ..exact_truth.montecarlo import batch_se, cell_g, iact_geyer, window_means
from ..exact_truth.targeting import GRID_ID, OK, STRUCTURALLY_UNREACHABLE, solve
from . import cells as cellmod
from . import plan_check

ROOT = Path(__file__).resolve().parents[1]
APPROVALS = ROOT / "sim_approvals.json"
CELL_LIST = "v2_4_cell_list.json"
TRUTH_TABLE = "v2_4_truth_table.json"
RECORD = Path(__file__).resolve().parent / "logs" / "generator_record.json"
S_OBS = 0.5
S_NEW_D3 = 2.0
D3_STRENGTH = 2.0
CONV_TOL = 1e-7
BASE_GRID = Grid(n_z=8001, n_gh=64, n_x=8001)
MC_ROWS = 2**23
MC_CHUNK_ROWS = 2**20
MC_LOG2_N = (21, 22, 23)
MIN_BATCHES = 60
CHI2_LEVEL = 0.01
FAMILY_LEVEL = 0.01


def approved_core():
    entries = json.loads(APPROVALS.read_text(encoding="utf-8"))["entries"]
    hit = [e for e in entries if e.get("item") == "SIM-v2.4-G" and e.get("decision") == "approved"]
    return hit[-1]["plan_core_sha256"] if hit else None


def refuse_unless_approved(plan):
    core = plan_check.core_sha256(plan)
    if approved_core() != core:
        raise SystemExit("REFUSED: no SIM-v2.4-G approval bound to plan_core " + core)
    return core


def curve(ex, spec):
    k, f = spec["kind"], spec.get("family")
    if k == "D0":
        return lambda s: ex.truth_d0(S_OBS, f, s)
    if k == "D0U":
        return lambda s: ex.truth_unobserved_both(S_OBS, f, s)
    if k == "D1":
        return lambda s: ex.truth_d1(S_OBS, f, s, spec["length"])
    if k == "D2":
        return lambda s: ex.truth_d2(S_OBS, spec["length"], f, s)
    raise ValueError(k)


def computed(ex, spec):
    k = spec["kind"]
    if k == "H0EQ_D2":
        return ex.truth_d2(S_OBS, spec["length"])
    if k == "D3":
        return ex.truth_d3(S_OBS, "F1", D3_STRENGTH, S_NEW_D3)
    if k == "X06":
        return ex.truth_new_only_observes(S_OBS)
    raise ValueError(k)


def run_process(args):
    dyn, proc, items = args
    base = Exact(proc, BASE_GRID)
    dbl = Exact(proc, BASE_GRID.doubled())
    out = {}
    for pid, spec in items:
        if spec["kind"] in ("H0EQ_D2", "D3", "X06"):
            tb, td = computed(base, spec), computed(dbl, spec)
            rec = {"status": OK, "strength": None, "truth_base": tb, "truth_doubled": td}
        else:
            r = solve(curve(base, spec), spec["family"], spec["target"])
            rec = {
                "status": r["status"],
                "strength": r["strength"],
                "grid_min_index": r["grid_min_index"],
                "min_negative": r["min_negative"],
                "truth_base": None,
                "truth_doubled": None,
            }
            if r["status"] == OK:
                rec["truth_base"] = curve(base, spec)(r["strength"])
                rec["truth_doubled"] = curve(dbl, spec)(r["strength"])
        if rec["truth_base"] is not None:
            rec["abs_change"] = abs(rec["truth_base"] - rec["truth_doubled"])
            if rec["abs_change"] > CONV_TOL:
                rec["status"] = "CONVERGENCE_FAIL"
        out[pid] = {**spec, **rec, "dynamics": dyn}
    out["__a__|" + dyn] = {
        "a_base": base.a,
        "a_doubled": dbl.a,
        "a_abs_change": abs(base.a - dbl.a),
    }
    return out


def tables(plan, outdir):
    cl = cellmod.build(plan)
    specs = cellmod.problem_specs(cl)
    procs = cellmod.processes(plan)
    by_dyn = {}
    for pid, spec in specs.items():
        dyn = cellmod.dynamics_of(spec["process"])
        by_dyn.setdefault(dyn, []).append((pid, spec))
    jobs = [(dyn, procs[dyn], sorted(items)) for dyn, items in sorted(by_dyn.items())]
    jobs.sort(key=lambda j: -len(j[2]))
    with Pool(4) as pool:
        parts = pool.map(run_process, jobs)
    table = {}
    for part in parts:
        table.update(part)
    a_info = {k.split("|", 1)[1]: v for k, v in table.items() if k.startswith("__a__")}
    table = {k: v for k, v in table.items() if not k.startswith("__a__")}
    for c in cl:
        sts = [table[p]["status"] for p in c["problems"]]
        bad = [s for s in sts if s != OK]
        c["generator_status"] = bad[0] if bad else OK
        c["status_reason"] = (
            "target outside the family's attainable range on the core range"
            if c["generator_status"] == STRUCTURALLY_UNREACHABLE
            else ("" if not bad else "generator stop: " + bad[0])
        )
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    listed = [{k: v for k, v in c.items() if k != "problems"} for c in cl]
    (out / CELL_LIST).write_bytes(cellmod.serialize(listed))
    tt = {
        "grid": GRID_ID,
        "s": S_OBS,
        "base_grid": [8001, 64, 8001],
        "doubled_grid": [16001, 128, 16001],
        "problem_rule": (
            "Z cross: D0|proc|Fa|0.001 and D0|proc|Fb|0.001; Z H0_eq_D2: H0EQ_D2|proc|n; "
            "PW D0: D0|proc|F|effect; PW D1/D2: D|proc|F|effect|n; D3: D3|proc; "
            "SX: SX|X|F|effect (X05 on the unobserved loss); X06: X06; "
            "Z H0_eq_D0 and SX nulls: truth 0 by exchangeability"
        ),
        "a": a_info,
        "problems": table,
    }
    (out / TRUTH_TABLE).write_bytes(cellmod.serialize(tt))


def mc_rng(core, cell_id, part):
    s = "|".join(["gen_mc", core, cell_id, str(part)])
    return np.random.Generator(
        np.random.PCG64(int(hashlib.sha256(s.encode("utf-8")).hexdigest()[:16], 16))
    )


def mc_cell(plan, tt, cid):
    """Translate a plan cell id into an exact_truth Monte Carlo cell and its exact truth."""
    block, pid, info, fam, target, d, n = cid.split("|")
    n = int(n)
    probs = tt["problems"]
    dyn = cellmod.dynamics_of(pid)
    c = {"s": S_OBS, "info": info, "proc": dyn}
    if block == "Z":
        a, b = fam.split("-")
        pa, pb = probs[f"D0|{pid}|{a}|0.001"], probs[f"D0|{pid}|{b}|0.001"]
        c.update(kind="CROSS", f_new=a, k_new=pa["strength"], f_comp=b, k_comp=pb["strength"])
        return c, pb["truth_base"] - pa["truth_base"]
    if block == "D3":
        c.update(kind="D3", f="F1", k=D3_STRENGTH, s_new=S_NEW_D3)
        return c, probs[f"D3|{pid}"]["truth_base"]
    if block == "SX" and pid == "X06":
        c.update(kind="NEW_ONLY_OBS")
        return c, probs["X06"]["truth_base"]
    if block == "SX":
        p = probs[f"SX|{pid}|{fam}|{target}"]
        c.update(kind="UNOBS_BOTH" if pid == "X05" else "D0", f=fam, k=p["strength"])
        return c, p["truth_base"]
    if d == "D0":
        p = probs[f"D0|{pid}|{fam}|{target}"]
        c.update(kind="D0", f=fam, k=p["strength"])
        return c, p["truth_base"]
    p = probs[f"{d}|{pid}|{fam}|{target}|{n}"]
    c.update(kind=d, f=fam, k=p["strength"], window=n)
    return c, p["truth_base"]


def cross_check(plan, core, tt):
    procs = cellmod.processes(plan)
    exacts = {}
    rows, zs = [], []
    for cid in plan["mc_cross_check"]["cells"]:
        c, truth = mc_cell(plan, tt, cid)
        if c["proc"] not in exacts:
            exacts[c["proc"]] = Exact(procs[c["proc"]], BASE_GRID)
        ex = exacts[c["proc"]]
        if c.get("window"):
            w = c["window"]
            rng = mc_rng(core, cid, "windows")
            wm = np.concatenate(
                [
                    window_means(ex, c, MC_CHUNK_ROWS // w, rng)
                    for _ in range(MC_ROWS // MC_CHUNK_ROWS)
                ]
            )
            se = float(wm.std(ddof=1) / math.sqrt(wm.size))
            z = (float(wm.mean()) - truth) / se
            rows.append({"cell": cid, "z": round(z, 3), "windows": int(wm.size)})
        else:
            for log2n in MC_LOG2_N:
                g = cell_g(ex, c, 2**log2n, mc_rng(core, cid, log2n))
                tau = iact_geyer(g)
                b = 1 << max(0, math.ceil(math.log2(50 * tau)))
                if g.size // b >= MIN_BATCHES:
                    break
            se, nb = batch_se(g, b)
            z = (float(g.mean()) - truth) / se
            rows.append({"cell": cid, "z": round(z, 3), "log2_n": log2n, "batches": nb})
        zs.append(z)
        print("MC", cid, f"z={z:+.2f}", flush=True)
    u = len(zs)
    stat = sum(z * z for z in zs)
    crit = float(chi2.ppf(1 - CHI2_LEVEL, u))
    zcrit = float(norm.ppf(1 - FAMILY_LEVEL / (2 * u)))
    worst = max(abs(z) for z in zs)
    return {
        "cells": u,
        "chi2": {"statistic": round(stat, 2), "critical": round(crit, 2), "pass": stat <= crit},
        "bonferroni": {
            "max_abs_z": round(worst, 3),
            "critical": round(zcrit, 3),
            "pass": worst <= zcrit,
        },
        "per_cell": rows,
        "pass": stat <= crit and worst <= zcrit,
    }


def tally(cells, key_fn, pred):
    out = {}
    for c in cells:
        if pred(c):
            k = key_fn(c)
            out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def stop_conditions(cells):
    unreach = [c for c in cells if c["generator_status"] == STRUCTURALLY_UNREACHABLE]
    z_unreach = [c["cell_id"] for c in unreach if c["block"] == "Z"]
    sc_share = {}
    for n in sorted({c["length"] for c in cells}):
        sc = [c for c in cells if c["in_scenario_set"] and c["length"] == n]
        bad = sum(1 for c in sc if c["generator_status"] != OK)
        sc_share[str(n)] = {"scenario_cells": len(sc), "unreachable": bad, "share": bad / len(sc)}
    pw = [c for c in cells if c["block"] == "PW"]
    fam_all = [
        f
        for f in cellmod.FAMILIES
        if any(c["family"] == f for c in pw)
        and all(c["generator_status"] != OK for c in pw if c["family"] == f)
    ]
    proc_all = [
        p
        for p in sorted({c["process"] for c in pw})
        if all(c["generator_status"] != OK for c in pw if c["process"] == p)
    ]
    other = [
        c["cell_id"] for c in cells if c["generator_status"] not in (OK, STRUCTURALLY_UNREACHABLE)
    ]
    stops = {
        "any_Z_L_unreachable": bool(z_unreach),
        "scenario_share_over_10pct": any(v["share"] > 0.10 for v in sc_share.values()),
        "family_with_all_power_unreachable": fam_all,
        "process_with_all_power_unreachable": proc_all,
        "non_monotone_or_convergence_fail": len(other),
    }
    halted = (
        stops["any_Z_L_unreachable"]
        or stops["scenario_share_over_10pct"]
        or bool(fam_all)
        or bool(proc_all)
        or bool(other)
    )
    counts = {
        "total_unreachable_cells": len(unreach),
        "by_block": tally(unreach, lambda c: c["block"], lambda c: True),
        "PW_by_family": tally(unreach, lambda c: c["family"], lambda c: c["block"] == "PW"),
        "PW_by_effect": tally(unreach, lambda c: c["target"], lambda c: c["block"] == "PW"),
        "PW_by_D": tally(unreach, lambda c: c["degradation"], lambda c: c["block"] == "PW"),
        "PW_by_process": tally(unreach, lambda c: c["process"], lambda c: c["block"] == "PW"),
        "PW_by_family_effect_D": tally(
            unreach,
            lambda c: f"{c['family']}|{c['target']}|{c['degradation']}",
            lambda c: c["block"] == "PW",
        ),
        "SX_by_process_family_effect": tally(
            unreach,
            lambda c: f"{c['process']}|{c['family']}|{c['target']}",
            lambda c: c["block"] == "SX",
        ),
        "scenario_share_by_length": sc_share,
    }
    return halted, stops, z_unreach, counts


def check(plan, core, tables_dir, rerun_dir):
    td, rd = Path(tables_dir), Path(rerun_dir)
    hashes = {}
    for name in (CELL_LIST, TRUTH_TABLE):
        a, b = (td / name).read_bytes(), (rd / name).read_bytes()
        hashes[name] = {"sha256": hashlib.sha256(a).hexdigest(), "regeneration_identical": a == b}
    cells = json.loads((td / CELL_LIST).read_text())
    tt = json.loads((td / TRUTH_TABLE).read_text())
    probs = tt["problems"]
    conv = max(p.get("abs_change", 0.0) for p in probs.values())
    a_conv = max(v["a_abs_change"] for v in tt["a"].values())
    halted, stops, z_unreach, counts = stop_conditions(cells)
    shape = {
        "D2_dip_problems": sum(
            1
            for p in probs.values()
            if p["kind"] == "D2" and p.get("min_negative") and p.get("grid_min_index", 0) > 0
        ),
        "non_D2_min_not_neutral": sum(
            1
            for p in probs.values()
            if p["kind"] in ("D0", "D0U", "D1") and p.get("grid_min_index", 0) != 0
        ),
    }
    mc = None
    if not halted:
        mc = cross_check(plan, core, tt)
        halted = not mc["pass"]
    status_counts = tally(cells, lambda c: c["generator_status"], lambda c: True)
    k5 = plan["confirmation_items"]["K5_replicates"]["value"]
    ok_cells = [c for c in cells if c["generator_status"] == OK]

    def evals(stage, nmeth, pred):
        return sum(
            c["reps_per_stage"][stage] * nmeth for c in ok_cells if stage in c["stages"] and pred(c)
        )

    lengths = plan["cells"]["lengths"]
    reduced = {
        "S_null": evals("S", 11, lambda c: c["block"] == "Z"),
        "S_scenario": evals("S", 11, lambda c: c["block"] == "PW"),
        "C_null": evals("C", 2, lambda c: c["block"] == "Z"),
        "C_power": evals("C", 2, lambda c: c["block"] == "PW"),
        "C_D3": evals("C", 2, lambda c: c["block"] == "D3"),
        "C_sensitivity": evals("C", 2, lambda c: c["block"] == "SX"),
        "V_null_per_length": evals("V", 2, lambda c: c["block"] == "Z") // len(lengths),
        "V_power_per_length_max": max(
            evals("V", 2, lambda c, n=n: c["block"] == "PW" and c["length"] == n) for n in lengths
        ),
        "V_D3_per_length": evals("V", 2, lambda c: c["block"] == "D3") // len(lengths),
    }
    del k5
    rec = {
        "record": "P8C-SIM-v2.4 generator G",
        "approval": "SIM-v2.4-G",
        "plan_core_sha256": core,
        "status": "GENERATOR_INCOMPLETE" if halted else "COMPLETE",
        "outputs": hashes,
        "K12_candidate_sha256": hashes[CELL_LIST]["sha256"],
        "truth_table_sha256": hashes[TRUTH_TABLE]["sha256"],
        "cells": len(cells),
        "targeting_problems": sum(1 for p in probs.values() if p.get("family")),
        "computed_problems": sum(1 for p in probs.values() if not p.get("family")),
        "convergence": {
            "max_truth_abs_change": f"{conv:.2e}",
            "max_a_abs_change": f"{a_conv:.2e}",
            "tol": CONV_TOL,
            "pass": conv <= CONV_TOL,
        },
        "cell_status_counts": status_counts,
        "structurally_unreachable": counts,
        "stop_conditions": stops,
        "Z_L_unreachable_cells": z_unreach,
        "shape": shape,
        "mc_cross_check": mc
        if mc is not None
        else "NOT_RUN (generator halted before the cross-check)",
        "method_evaluations_after_exclusion": reduced,
        "not_used": (
            "y, d, window means of d, SE_win, uncertainty methods, decision functions (not OCRC)"
        ),
    }
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("GENERATOR", rec["status"], json.dumps(stops), flush=True)


def main():
    plan = plan_check.load_plan()
    core = refuse_unless_approved(plan)
    t0 = time.monotonic()
    if sys.argv[1] == "tables":
        tables(plan, sys.argv[2])
    elif sys.argv[1] == "check":
        check(plan, core, sys.argv[2], sys.argv[3])
    else:
        raise SystemExit("usage: tables <dir> | check <dir> <rerun_dir>")
    print("ELAPSED_MIN", round((time.monotonic() - t0) / 60, 1), flush=True)


if __name__ == "__main__":
    main()
