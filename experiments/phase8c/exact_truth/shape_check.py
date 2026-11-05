"""Shape check of the truth curves on the core ranges (decision record section 12).

Non-plan parameters only. Logs categorical flags and one closed-form difference
(|l(F4, c = 0) - Var(p0)|); no truth value is written.
  - D2 curves for F1..F4: grid-minimum index, whether the minimum is negative,
    whether the segment after the minimum is strictly increasing;
  - D0 / D1 / cross-comparator curves: same flags (the rule is applied uniformly);
  - F4 upper bound: l(F4, c) is largest at c = 0 and equals Var(p0) there.
"""

import json
from pathlib import Path

import numpy as np

from .kernels import Exact
from .targeting import GRID_ID, GRIDS
from .verify import BASE_GRID, PROCS, S_OBS

OUT = Path(__file__).resolve().parent / "logs" / "shape_check.json"
WINDOW = 120
EXTRA_PROCS = {"C_ar_lowvar": {"kind": "ar", "rho": 0.9, "sigma": 0.3, "rate": 0.1}}


def flags(vals):
    i_min = int(np.argmin(vals))
    seg = vals[i_min:]
    return {
        "grid_min_index": i_min,
        "min_negative": bool(vals[i_min] < 0.0),
        "ascending_after_min": bool(all(b > a for a, b in zip(seg, seg[1:], strict=False))),
    }


def main():
    out = {"grid": GRID_ID, "window": WINDOW, "s": S_OBS, "processes": {}}
    allp = {**PROCS, **EXTRA_PROCS}
    for pid, proc in allp.items():
        ex = Exact(proc, BASE_GRID)
        rec = {}
        for fam, grid in GRIDS.items():
            d0 = [ex.truth_d0(S_OBS, fam, k) for k in grid]
            d1 = [ex.truth_d1(S_OBS, fam, k, WINDOW) for k in grid]
            d2 = [ex.truth_d2(S_OBS, WINDOW, fam, k) for k in grid]
            rec[fam] = {"D0_and_cross": flags(d0), "D1": flags(d1), "D2": flags(d2)}
            if fam == "F4":
                var = ex.var_p0(S_OBS)
                rec[fam]["F4_c0_minus_var_p0_abs"] = f"{abs(d0[-1] - var):.1e}"
                rec[fam]["F4_max_at_c0"] = bool(int(np.argmax(d0)) == len(d0) - 1)
                rec[fam]["F4_mean_p0_minus_rate_abs"] = (
                    f"{abs(ex.mean_p0(S_OBS) - proc['rate']):.1e}"
                )
        out["processes"][pid] = rec
        print("SHAPE", pid, json.dumps(rec), flush=True)
    d2f = [out["processes"][p][f]["D2"] for p in allp for f in ("F1", "F3")]
    out["claim_D2_F1_F3_dip_then_rise"] = {
        "cases": len(d2f),
        "min_negative_and_interior": sum(
            1 for d in d2f if d["min_negative"] and d["grid_min_index"] > 0
        ),
        "ascending_after_min": sum(1 for d in d2f if d["ascending_after_min"]),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print("CLAIM", json.dumps(out["claim_D2_F1_F3_dip_then_rise"]), flush=True)


if __name__ == "__main__":
    main()
