"""Exact-truth method verification (decision record section 11 item 2; re-run after
the section 12 fixes: one evaluation window per replicate, no wrap, comparator
distortion after onset only).

Pre-fixed criteria: overall chi-square at level 0.01, per-cell Bonferroni |z| at
family level 0.01, grid-doubling change <= 1e-7. Logs comparison statistics only
(z, chi-square, grid change, pass flags); no truth value is written.
Parameters are NOT those of the plan's P01-P10 or X01-X08.
"""

import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.stats import chi2, norm

from .kernels import Exact, Grid
from .montecarlo import batch_se, cell_g, iact_geyer, rng_for, window_means

OUT = Path(__file__).resolve().parent / "logs" / "verification_r2.json"
CHI2_LEVEL = 0.01
FAMILY_LEVEL = 0.01
CONV_TOL = 1e-7
BASE_GRID = Grid(n_z=8001, n_gh=64, n_x=8001)
LOG2_N = (21, 22, 23)
MIN_BATCHES = 60
WINDOW_ROWS = 2**23  # total evaluation rows per window cell (independent windows)
WINDOW_CHUNK_ROWS = 2**20
D2_STRENGTHS = (("F1", 1.3), ("F1", 3.0), ("F3", 1.3), ("F3", 2.5))

# verification-only parameters (not plan values)
PROCS = {
    "A_ar": {"kind": "ar", "rho": 0.8, "sigma": 0.5, "rate": 0.2},
    "B_rs": {
        "kind": "rs",
        "rho": 0.85,
        "sigma": 0.5,
        "rate": 0.18,
        "kappa": 2.5,
        "p_ct": 0.01,
        "p_tc": 0.02,
    },
}
S_OBS = 0.6
S_NEW_D3 = 2.0
STRENGTH = {"F1": 1.3, "F2": 0.75, "F3": 1.3, "F4": 0.75}
PAIRS = (
    ("F1", 1.2, "F2", 0.8),
    ("F3", 1.2, "F4", 0.8),
    ("F1", 1.15, "F4", 0.7),
    ("F2", 0.85, "F3", 1.25),
)
WINDOWS = (120, 75)


def cells():
    out = []
    for pid in PROCS:
        for info in ("shared", "different"):
            for f, k in STRENGTH.items():
                out.append(
                    {
                        "id": f"{pid}|{info}|D0|{f}",
                        "proc": pid,
                        "kind": "D0",
                        "info": info,
                        "f": f,
                        "k": k,
                    }
                )
            for f1, k1, f2, k2 in PAIRS:
                out.append(
                    {
                        "id": f"{pid}|{info}|CROSS|{f1}-{f2}",
                        "proc": pid,
                        "kind": "CROSS",
                        "info": info,
                        "f_new": f1,
                        "k_new": k1,
                        "f_comp": f2,
                        "k_comp": k2,
                    }
                )
            for w in WINDOWS:
                out.append(
                    {
                        "id": f"{pid}|{info}|D1|F3|w{w}",
                        "proc": pid,
                        "kind": "D1",
                        "info": info,
                        "f": "F3",
                        "k": 1.3,
                        "window": w,
                    }
                )
                for f, k in D2_STRENGTHS:
                    out.append(
                        {
                            "id": f"{pid}|{info}|D2|{f}{k}|w{w}",
                            "proc": pid,
                            "kind": "D2",
                            "info": info,
                            "f": f,
                            "k": k,
                            "window": w,
                        }
                    )
        for w in WINDOWS:
            out.append(
                {
                    "id": f"{pid}|different|D2|null|w{w}",
                    "proc": pid,
                    "kind": "D2",
                    "info": "different",
                    "f": None,
                    "k": None,
                    "window": w,
                }
            )
        out.append(
            {
                "id": f"{pid}|different|D3",
                "proc": pid,
                "kind": "D3",
                "info": "different",
                "f": "F1",
                "k": 1.7,
                "s_new": S_NEW_D3,
            }
        )
    for f in ("F1", "F3"):
        out.append(
            {
                "id": f"B_rs|different|UNOBS_BOTH|{f}",
                "proc": "B_rs",
                "kind": "UNOBS_BOTH",
                "info": "different",
                "f": f,
                "k": STRENGTH[f],
            }
        )
    out.append(
        {
            "id": "B_rs|different|NEW_ONLY_OBS",
            "proc": "B_rs",
            "kind": "NEW_ONLY_OBS",
            "info": "different",
        }
    )
    for c in out:
        c["s"] = S_OBS
    return out


def exact_truth(ex, c):
    s, k = c["s"], c["kind"]
    if k == "D0":
        return ex.truth_d0(s, c["f"], c["k"])
    if k == "CROSS":
        return ex.truth_cross(s, c["f_new"], c["k_new"], c["f_comp"], c["k_comp"])
    if k == "D1":
        return ex.truth_d1(s, c["f"], c["k"], c["window"])
    if k == "D2":
        return ex.truth_d2(s, c["window"], c["f"], c["k"])
    if k == "D3":
        return ex.truth_d3(s, c["f"], c["k"], c["s_new"])
    if k == "UNOBS_BOTH":
        return ex.truth_unobserved_both(s, c["f"], c["k"])
    if k == "NEW_ONLY_OBS":
        return ex.truth_new_only_observes(s)
    raise ValueError(k)


def main():
    t0 = time.monotonic()
    cl = cells()
    exact_base = {pid: Exact(p, BASE_GRID) for pid, p in PROCS.items()}
    exact_dbl = {pid: Exact(p, BASE_GRID.doubled()) for pid, p in PROCS.items()}
    truths, max_change = {}, 0.0
    for c in cl:
        tb = exact_truth(exact_base[c["proc"]], c)
        td = exact_truth(exact_dbl[c["proc"]], c)
        truths[c["id"]] = tb
        max_change = max(max_change, abs(tb - td))
    max_a_change = max(abs(exact_base[p].a - exact_dbl[p].a) for p in PROCS)
    conv_pass = max_change <= CONV_TOL
    print(
        "CONVERGENCE",
        "PASS" if conv_pass else "FAIL",
        f"max_grid_change={max_change:.2e}",
        flush=True,
    )
    results, zs, degenerate = [], [], []
    for c in cl:
        ex = exact_base[c["proc"]]
        if c.get("window"):
            w = c["window"]
            per_chunk = WINDOW_CHUNK_ROWS // w
            n_chunks = WINDOW_ROWS // WINDOW_CHUNK_ROWS
            rng = rng_for(c["id"], "windows")
            wm = [window_means(ex, c, per_chunk, rng) for _ in range(n_chunks)]
            wm = np.concatenate(wm)
            if wm.max() == wm.min():
                ok = float(wm[0]) == 0.0 and truths[c["id"]] == 0.0
                degenerate.append({"cell": c["id"], "exact_zero_match": ok})
                continue
            se = float(wm.std(ddof=1) / math.sqrt(wm.size))
            z = (float(wm.mean()) - truths[c["id"]]) / se
            zs.append(z)
            results.append({"cell": c["id"], "z": round(z, 3), "windows": int(wm.size)})
            print("CELL", c["id"], f"z={z:+.2f}", flush=True)
            continue
        for log2n in LOG2_N:
            g = cell_g(ex, c, 2**log2n, rng_for(c["id"], log2n))
            if g.max() == g.min():
                break
            tau = iact_geyer(g)
            b = 1 << max(0, math.ceil(math.log2(50 * tau)))
            if g.size // b >= MIN_BATCHES:
                break
        if g.max() == g.min():
            ok = float(g[0]) == 0.0 and truths[c["id"]] == 0.0
            degenerate.append({"cell": c["id"], "exact_zero_match": ok})
            continue
        se, nb = batch_se(g, b)
        z = (float(g.mean()) - truths[c["id"]]) / se
        zs.append(z)
        results.append({"cell": c["id"], "z": round(z, 3), "log2_n": log2n, "batches": nb})
        print("CELL", c["id"], f"z={z:+.2f}", flush=True)
    u = len(zs)
    stat = sum(z * z for z in zs)
    crit = float(chi2.ppf(1 - CHI2_LEVEL, u))
    zcrit = float(norm.ppf(1 - FAMILY_LEVEL / (2 * u)))
    worst = max(abs(z) for z in zs)
    chi2_pass = stat <= crit
    bonf_pass = worst <= zcrit
    deg_pass = all(d["exact_zero_match"] for d in degenerate)
    overall = conv_pass and chi2_pass and bonf_pass and deg_pass
    out = {
        "note": (
            "comparison statistics only; verification-only parameters (not plan "
            "P01-P10/X01-X08); no y, d, SE_win, methods or decision functions; "
            "window cells D1/D2 use independent replicate windows (section 12)"
        ),
        "criteria": {
            "chi2_level": CHI2_LEVEL,
            "family_level": FAMILY_LEVEL,
            "grid_doubling_tol": CONV_TOL,
        },
        "convergence": {
            "max_truth_change": f"{max_change:.2e}",
            "max_a_change": f"{max_a_change:.2e}",
            "pass": conv_pass,
        },
        "cells_compared": u,
        "chi2": {"statistic": round(stat, 2), "critical": round(crit, 2), "pass": chi2_pass},
        "bonferroni": {
            "max_abs_z": round(worst, 3),
            "critical": round(zcrit, 3),
            "pass": bonf_pass,
        },
        "degenerate_cells": degenerate,
        "per_cell": results,
        "not_derivable_cells": [],
        "overall": "PASS" if overall else "FAIL",
        "elapsed_minutes": round((time.monotonic() - t0) / 60, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(
        "CHI2",
        f"{stat:.2f}",
        "<=",
        f"{crit:.2f}",
        chi2_pass,
        "| MAX|z|",
        f"{worst:.2f}",
        "<=",
        f"{zcrit:.2f}",
        bonf_pass,
        flush=True,
    )
    print("OVERALL", out["overall"], flush=True)


if __name__ == "__main__":
    main()
