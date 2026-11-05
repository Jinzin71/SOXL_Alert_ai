"""Pilot P of P8C-SIM-v2.4 (approval SIM-v2.4-P, K17): kernel timing on synthetic inputs.

Times replicate generation, HAC, MBB, SB and result-record I/O for every plan length,
then applies the plan's cost model to the generator's cell list (counts and
replicates only). Outputs {unit, n, L_b, B, reps, wall time, ops} and cost
predictions. No decision function is imported; no plan-cell d, y or method output
is computed; K11 and K20 are not set (candidates only).
"""

import hashlib
import json
import statistics
import time
from pathlib import Path

import numpy as np

from ..exact_truth.kernels import Exact, Grid
from ..generator import plan_check
from . import kernels as pk

ROOT = Path(__file__).resolve().parents[1]
APPROVALS = ROOT / "sim_approvals.json"
CELL_LIST = ROOT / "v2_4_cell_list.json"
G_RECORD = ROOT / "generator" / "logs" / "generator_record.json"
OUT = Path(__file__).resolve().parent / "logs" / "pilot_record.json"
# synthetic, non-plan process (regime switching: the more expensive generator branch)
SYNTH = {
    "kind": "rs",
    "rho": 0.95,
    "sigma": 0.55,
    "rate": 0.12,
    "kappa": 2.5,
    "p_ct": 0.004,
    "p_tc": 0.012,
}
ROWS_BEFORE = 200 + 1500 + 5
DEV_LABEL_ROWS = 1497
GEN_REPS = 60
HAC_REPS = 200
BOOT_REPS = 6
IO_RECORDS = 2000
HAC_LAGS = {"DM_NWauto": None, "DM_NW5": 5, "DM_NW10": 10, "DM_NW20": 20, "DM_NW40": 40}
MBB = {"MBB_L10": 10, "MBB_L20": 20, "MBB_L40": 40, "MBB_L60": 60}
SB = {"SB_L20": 20, "SB_L40": 40}


def rng_for(core, unit, n, rep):
    s = "|".join(["pilot", core, unit, str(n), str(rep)])
    return np.random.Generator(
        np.random.PCG64(int(hashlib.sha256(s.encode("utf-8")).hexdigest()[:16], 16))
    )


def refuse_unless_approved(plan):
    core = plan_check.core_sha256(plan)
    entries = json.loads(APPROVALS.read_text(encoding="utf-8"))["entries"]
    hit = [
        e
        for e in entries
        if e.get("item") == "SIM-v2.4-P"
        and e.get("decision") == "approved"
        and e.get("plan_core_sha256") == core
    ]
    grec = json.loads(G_RECORD.read_text(encoding="utf-8")) if G_RECORD.exists() else {}
    if not hit or grec.get("status") != "COMPLETE" or grec.get("plan_core_sha256") != core:
        raise SystemExit("REFUSED: SIM-v2.4-P approval or a COMPLETE generator record is missing")
    return core


def timed(fn, reps):
    ts = []
    for i in range(reps):
        t0 = time.perf_counter()
        fn(i)
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts)


def synthetic_series(rng, n):
    e = rng.standard_normal(n)
    out = np.empty(n)
    out[0] = e[0]
    for i in range(1, n):
        out[i] = 0.3 * out[i - 1] + e[i]
    return out * 1e-3


def measure(core, lengths):
    ex = Exact(SYNTH, Grid(8001, 64, 8001))
    tabs = ex.p0_tab(0.5)
    tab_x = ex.xgrid(0.5)
    rows = []
    for n in lengths:
        label_rows = DEV_LABEL_ROWS + n

        def gen(i, n=n, label_rows=label_rows):
            pk.replicate_generation(
                rng_for(core, "gen", n, i), SYNTH, ex.a, tab_x, tabs, n, ROWS_BEFORE, label_rows
            )

        t = timed(gen, GEN_REPS)
        rows.append(
            {
                "unit": "generation",
                "n": n,
                "L_b": None,
                "B": None,
                "reps": GEN_REPS,
                "wall_time_s": t,
                "ops": ROWS_BEFORE + n + 3,
            }
        )
        x = synthetic_series(rng_for(core, "series", n, 0), n)
        for m, lag in HAC_LAGS.items():
            lg = pk.auto_lag(n) if lag is None else lag
            t = timed(lambda i, lg=lg, x=x: pk.lrv_bartlett_bounds(x, lg), HAC_REPS)
            rows.append(
                {
                    "unit": m,
                    "n": n,
                    "L_b": lg,
                    "B": None,
                    "reps": HAC_REPS,
                    "wall_time_s": t,
                    "ops": n * (lg + 1),
                }
            )
        for B in (999, 2000):
            for m, L in MBB.items():
                t = timed(
                    lambda i, L=L, B=B, x=x, m=m, n=n: pk.quantile_bounds(
                        pk.mbb_means(x, L, B, rng_for(core, m, n, i))
                    ),
                    BOOT_REPS,
                )
                rows.append(
                    {
                        "unit": m,
                        "n": n,
                        "L_b": L,
                        "B": B,
                        "reps": BOOT_REPS,
                        "wall_time_s": t,
                        "ops": B * -(-n // L),
                    }
                )
            for m, L in SB.items():
                t = timed(
                    lambda i, L=L, B=B, x=x, m=m, n=n: pk.quantile_bounds(
                        pk.sb_means(x, L, B, rng_for(core, m, n, i))
                    ),
                    BOOT_REPS,
                )
                rows.append(
                    {
                        "unit": m,
                        "n": n,
                        "L_b": L,
                        "B": B,
                        "reps": BOOT_REPS,
                        "wall_time_s": t,
                        "ops": B * n,
                    }
                )
    recs = [
        {
            "cell_id": "Z|SYN|x|none|0|D0|504",
            "rep": i,
            "method": "M",
            "L": 0.0,
            "U": 0.0,
            "status": "S",
        }
        for i in range(IO_RECORDS)
    ]

    def io(i):
        "\n".join(json.dumps(r, separators=(",", ":")) for r in recs).encode("utf-8")

    t = timed(io, 20) / IO_RECORDS
    rows.append(
        {
            "unit": "io_per_method_record",
            "n": None,
            "L_b": None,
            "B": None,
            "reps": 20,
            "wall_time_s": t,
            "ops": 1,
        }
    )
    return rows


def lookup(rows, unit, n, B=None):
    for r in rows:
        if r["unit"] == unit and r["n"] == n and (B is None or r["B"] == B):
            return r["wall_time_s"]
    raise KeyError((unit, n, B))


def cost_model(plan, rows):
    methods = plan["confirmation_items"]["K9_methods"]["value"]
    bstage = plan["confirmation_items"]["K6_bootstrap_reps"]["value"]
    io = lookup(rows, "io_per_method_record", None)
    cells = [c for c in json.loads(CELL_LIST.read_text()) if c["generator_status"] == "OK"]
    lengths = plan["cells"]["lengths"]

    def mcost(m, n, B):
        return lookup(rows, m, n, None if m.startswith("DM_") else B) + io

    pair = {}
    for n in lengths:
        costs = {m: mcost(m, n, bstage["C"]) for m in methods}
        hac = [m for m in methods if m.startswith("DM_")]
        boot = [m for m in methods if not m.startswith("DM_")]
        low = min(costs[m] for m in hac) + min(costs[m] for m in boot)
        high = sum(sorted(costs.values())[-2:])
        pair[n] = (low, high)
    stage = {"S": 0.0, "C_low": 0.0, "C_high": 0.0}
    v_by_len = {}
    for c in cells:
        n = c["length"]
        gen = lookup(rows, "generation", n)
        reps = c["reps_per_stage"]
        if "S" in reps:
            all_m = sum(mcost(m, n, bstage["S"]) for m in methods)
            stage["S"] += reps["S"] * (gen + all_m)
        if "C" in reps:
            stage["C_low"] += reps["C"] * (gen + pair[n][0])
            stage["C_high"] += reps["C"] * (gen + pair[n][1])
        if "V" in reps:
            lo, hi = v_by_len.get(n, (0.0, 0.0))
            v_by_len[n] = (lo + reps["V"] * (gen + pair[n][0]), hi + reps["V"] * (gen + pair[n][1]))
    v_low = min(v[0] for v in v_by_len.values())
    v_high = max(v[1] for v in v_by_len.values())
    main_low = stage["S"] + stage["C_low"] + v_low
    main_high = stage["S"] + stage["C_high"] + v_high
    repro_low = 0.1 * (stage["S"] + stage["C_low"]) + v_low
    repro_high = 0.1 * (stage["S"] + stage["C_high"]) + v_high
    grec = json.loads(G_RECORD.read_text())
    h = 3600.0
    out = {
        "unit": "single-core CPU hours (measured kernel medians x replicate counts of the "
        "generator's OK cells); wall hours assume 4 parallel workers",
        "S_cpu_h": stage["S"] / h,
        "C_cpu_h": [stage["C_low"] / h, stage["C_high"] / h],
        "V_cpu_h_selected_length": [v_low / h, v_high / h],
        "main_cpu_h": [main_low / h, main_high / h],
        "reproduction_Q17_cpu_h": [repro_low / h, repro_high / h],
        "main_plus_repro_cpu_h": [(main_low + repro_low) / h, (main_high + repro_high) / h],
        "main_plus_repro_wall_h_4_workers": [
            (main_low + repro_low) / h / 4,
            (main_high + repro_high) / h / 4,
        ],
        "C_G_generator": grec.get("elapsed_note", "see generator logs"),
        "C_and_V_method_pair": "low = cheapest HAC + cheapest bootstrap; high = two most "
        "expensive methods (primary and sensitivity are unknown before S)",
    }
    upper = out["main_plus_repro_cpu_h"][1]
    out["K11_candidates_cpu_h"] = {f"x{f}": round(f * upper, 1) for f in (1.5, 2.0, 3.0)}
    out["K20_candidates"] = {
        "safety_factor": [1.5, 2.0, 3.0],
        "stop_at_stage_boundary": True,
        "rule": "K20.safety_factor x predicted (C_main + C_repro) <= K11 (C11); not set here",
    }
    return out


def main():
    plan = plan_check.load_plan()
    core = refuse_unless_approved(plan)
    t0 = time.monotonic()
    rows = measure(core, plan["cells"]["lengths"])
    cm = cost_model(plan, rows)
    rec = {
        "record": "P8C-SIM-v2.4 pilot P",
        "approval": "SIM-v2.4-P",
        "plan_core_sha256": core,
        "seed_namespace": "pilot",
        "synthetic_inputs": "non-plan regime-switching process for generation; AR(0.3) synthetic "
        "series for the method kernels; no plan-cell d, y or method output",
        "timings": rows,
        "cost_model": cm,
        "not_set": "K11 and K20 (candidates only; set at freeze 2, not approved)",
        "elapsed_min": round((time.monotonic() - t0) / 60, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("PILOT", json.dumps(cm), flush=True)


if __name__ == "__main__":
    main()
