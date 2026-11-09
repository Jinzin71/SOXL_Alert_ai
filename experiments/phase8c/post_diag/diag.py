"""SIM-v2.4 post-result diagnostic (report only; the SIM decision is unchanged).

Part 1 (protocol part1_bug_check): new replicates of fixed Z cells from the unchanged
generator in the 'postdiag' seed space; mean of dbar against the tabulated truth (z,
Bonferroni 0.01). Part 2: shape of d and dbar on the same replicates, and tables read
from the committed S shards (upper/lower tail rejection shares, size by group).

Nothing here runs an uncertainty method, evaluates a relaxed criterion or another
method, or writes outside experiments/phase8c/post_diag/results/.

  python -m experiments.phase8c.post_diag.diag replicates [--workers W]
  python -m experiments.phase8c.post_diag.diag shards
"""

import argparse
import glob
import json
import math
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..generator import cells as gcells
from ..sim_main import common as cm
from ..sim_main import criteria
from ..sim_main.generation import Tables, generate, spec_for
from ..sim_main.shards import cell_truth

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "protocol.json"
OUT = HERE / "results"
STAGE_LABEL = "postdiag"
BATCH = 250
ACF_LAGS = (1, 2, 3, 5, 10, 20)
Z_TAIL = (1.6448536269514722, 1.959963984540054)


def _jsonable(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, np.bool_)):
        return o.item()
    raise TypeError(type(o).__name__)


def _dump(path, obj):
    path.write_text(json.dumps(obj, indent=1, sort_keys=True, default=_jsonable) + "\n", encoding="utf-8")


def _load():
    plan_bytes = cm.PLAN.read_bytes()
    plan = json.loads(plan_bytes)
    truth = cm.load_json(cm.TRUTH_TABLE)
    cells = {c["cell_id"]: c for c in cm.load_json(cm.CELL_LIST)}
    a_values = {k: v["a_base"] for k, v in truth["a"].items()}
    tables = Tables(gcells.processes(plan), a_values)
    return plan, cm.sha256_bytes(plan_bytes), truth, cells, tables


class Acc:
    """Streaming sums for one cell (raw moments of d and of dbar, ACF, tails)."""

    def __init__(self):
        self.dbar = []
        self.n_rows = 0
        self.s = np.zeros(5)  # sum d^k, k = 0..4 (shifted by a pilot centre)
        self.centre = None
        self.acf = np.zeros(len(ACF_LAGS))
        self.top = []  # per batch: share of the centred sum of squares from the top 1% rows
        self.batches = 0

    def add(self, d):
        if self.centre is None:
            self.centre = float(d.mean())
        x = d - self.centre
        self.dbar.append(d.mean(axis=1))
        self.n_rows += x.size
        for k in range(1, 5):
            self.s[k] += float((x**k).sum())
        xc = d - d.mean(axis=1, keepdims=True)
        v = (xc * xc).mean(axis=1)
        for i, lag in enumerate(ACF_LAGS):
            self.acf[i] += float(((xc[:, lag:] * xc[:, :-lag]).mean(axis=1) / v).sum())
        flat = (xc * xc).ravel()
        k = max(1, int(round(0.01 * flat.size)))
        self.top.append(float(np.partition(flat, -k)[-k:].sum() / flat.sum()))
        self.batches += d.shape[0]


def _moments(sums, n, centre):
    m1 = sums[1] / n
    raw = [sums[k] / n for k in range(5)]
    mu = m1
    c2 = raw[2] - mu**2
    c3 = raw[3] - 3 * mu * raw[2] + 2 * mu**3
    c4 = raw[4] - 4 * mu * raw[3] + 6 * mu**2 * raw[2] - 3 * mu**4
    return {
        "mean": centre + mu,
        "sd": math.sqrt(c2),
        "skewness": c3 / c2**1.5,
        "excess_kurtosis": c4 / c2**2 - 3.0,
    }


def _shape(x):
    x = np.asarray(x, dtype=float)
    m = x.mean()
    c = x - m
    c2 = (c * c).mean()
    return {
        "skewness": float((c**3).mean() / c2**1.5),
        "excess_kurtosis": float((c**4).mean() / c2**2 - 3.0),
    }


def run_cell(cell_id):
    plan, plan_sha, truth, cells, tables = _load()
    proto = cm.load_json(PROTOCOL)["part1_bug_check"]
    reps_total = proto["replicates_per_cell"]
    cell = cells[cell_id]
    spec = spec_for(cell, truth["problems"])
    acc = Acc()
    for start in range(0, reps_total, BATCH):
        reps = list(range(start, min(reps_total, start + BATCH)))
        d, _ = generate(spec, tables, plan_sha, STAGE_LABEL, reps)
        acc.add(d)
    dbar = np.concatenate(acc.dbar)
    tv = float(cell_truth(cell, truth))
    R = dbar.size
    sd = float(dbar.std(ddof=1))
    se = sd / math.sqrt(R)
    z = (float(dbar.mean()) - tv) / se
    crit = proto["critical_abs_z"]
    std = (dbar - tv) / sd
    top_share = float(np.mean(acc.top))
    return {
        "cell_id": cell_id,
        "replicates": R,
        "n": spec.n,
        "truth": tv,
        "mean_dbar": float(dbar.mean()),
        "sd_dbar": sd,
        "se_mean": se,
        "z": z,
        "abs_z_exceeds_critical": bool(abs(z) > crit),
        "detectable_bias": crit * se,
        "d_rows": _moments(acc.s, acc.n_rows, acc.centre),
        "dbar_shape": _shape(dbar),
        "dbar_tail_shares": {
            f"{zt:.4f}": {"upper": float((std > zt).mean()), "lower": float((std < -zt).mean())}
            for zt in Z_TAIL
        },
        "acf_mean": {str(lag): acc.acf[i] / acc.batches for i, lag in enumerate(ACF_LAGS)},
        "top1pct_share_of_centred_sum_of_squares": top_share,
        "centred_sum_of_squares_note": "per batch of 250 replicates, d centred on each replicate's mean; mean over batches",
    }


def cmd_replicates(workers):
    proto = cm.load_json(PROTOCOL)["part1_bug_check"]
    groups = {
        "target_F2_F3": proto["target_cells"],
        "control_F1_F2": proto["control_cells_pair_F1_F2"],
        "control_none_D0": proto["control_cells_base_null_none_D0"],
    }
    ids = [c for g in groups.values() for c in g]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        res = dict(zip(ids, ex.map(run_cell, ids)))
    any_bug = any(r["abs_z_exceeds_critical"] for r in res.values())
    out = {
        "status": "사후 진단, 판정 불변 (report only)",
        "protocol_sha256": cm.sha256_file(PROTOCOL),
        "seed_space": STAGE_LABEL,
        "critical_abs_z": proto["critical_abs_z"],
        "K": len(ids),
        "verdict": "BUG_SUSPECTED" if any_bug else "NO_MEAN_BIAS_DETECTED",
        "cells_exceeding": [c for c, r in res.items() if r["abs_z_exceeds_critical"]],
        "max_abs_z": max(abs(r["z"]) for r in res.values()),
        "groups": {g: [res[c] for c in v] for g, v in groups.items()},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "replicate_diagnostic.json"
    _dump(p, out)
    return p


def _null_type(fam, d):
    if fam == "none":
        return f"H0_eq_{d}"
    return f"H0_cross_{fam}"


def cmd_shards():
    sel = cm.load_json(cm.PHASE / "v2_4_selection_record.json")
    j05, i05, m0 = cm.ALPHAS.index(0.05), 1, cm.M_GRID.index(0.0)
    assert cm.ALPHAS[i05] == 0.05
    limit = criteria.cell_size_limit(0.05, 0.01, 0.05, 100, 1000)
    rec_limit = {
        L: v["size_criterion"]["DM_NW10"]["max_size"]
        - v["size_criterion"]["DM_NW10"]["worst_excess_over_limit"]
        for L, v in sel["per_length"].items()
    }
    rows = []
    for f in sorted(glob.glob(str(cm.RESULTS / "S" / "shard_*.json"))):
        if f.endswith(".meta.json"):
            continue
        for r in cm.load_json(f)["cells"]:
            cid = r["cell_id"]
            if not cid.startswith("Z|"):
                continue
            _, pid, info, fam, _, d, n = cid.split("|")
            for j, m in enumerate(r["methods"]):
                upper = criteria.size_rate(r["pass"][j][j05][m0], r["failed"][j], r["reps"])
                lower = r["fail_b"][j][j05] / r["reps"]
                rows.append(
                    {
                        "cell_id": cid,
                        "null_type": _null_type(fam, d),
                        "information": info,
                        "process": pid,
                        "length": int(n),
                        "method": m,
                        "size_upper": upper,
                        "lower_tail_rejection": lower,
                        "failed": r["failed"][j] / r["reps"],
                    }
                )

    def summ(sub):
        s = [x["size_upper"] for x in sub]
        lo = [x["lower_tail_rejection"] for x in sub]
        return {
            "cells_x_methods": len(sub),
            "size_worst": max(s),
            "size_median": statistics.median(s),
            "above_limit": sum(v > limit for v in s),
            "lower_tail_median": statistics.median(lo),
            "lower_tail_worst": max(lo),
        }

    tables = {}
    for key in ("null_type", "information", "process", "length", "method"):
        vals = sorted({x[key] for x in rows}, key=str)
        tables[key] = {str(v): summ([x for x in rows if x[key] == v]) for v in vals}
    cross = {}
    for nt in sorted({x["null_type"] for x in rows}):
        for key in ("information", "process", "length", "method"):
            sub = [x for x in rows if x["null_type"] == nt]
            vals = sorted({x[key] for x in sub}, key=str)
            cross.setdefault(nt, {})[key] = {
                str(v): summ([x for x in sub if x[key] == v]) for v in vals
            }
    tails = {}
    for nt in ("H0_cross_F2-F3", "H0_cross_F1-F2", "H0_eq_D0"):
        for m in sorted({x["method"] for x in rows}):
            sub = [x for x in rows if x["null_type"] == nt and x["method"] == m]
            tails.setdefault(nt, {})[m] = {
                "upper_median": statistics.median(x["size_upper"] for x in sub),
                "lower_median": statistics.median(x["lower_tail_rejection"] for x in sub),
                "upper_mean": statistics.fmean(x["size_upper"] for x in sub),
                "lower_mean": statistics.fmean(x["lower_tail_rejection"] for x in sub),
                "cells_upper_gt_lower": sum(
                    x["size_upper"] > x["lower_tail_rejection"] for x in sub
                ),
                "cells": len(sub),
            }
    out = {
        "status": "사후 진단, 판정 불변 (report only)",
        "source": "committed S shards (read only)",
        "alpha": 0.05,
        "m": 0.0,
        "per_cell_limit": limit,
        "per_cell_limit_in_selection_record": rec_limit,
        "upper_tail": "PASS share (L_0.05 > 0) with FAILED counted as PASS (K8) = the size",
        "lower_tail": "share with U_0.05 <= 0 (the mirror one-sided rejection; report only)",
        "by_group": tables,
        "by_null_type_and_group": cross,
        "tails_by_method": tails,
        "share_of_above_limit_in_F2_F3": sum(
            x["size_upper"] > limit for x in rows if x["null_type"] == "H0_cross_F2-F3"
        )
        / max(1, sum(x["size_upper"] > limit for x in rows)),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "shard_size_tables.json"
    _dump(p, out)
    return p


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["replicates", "shards"])
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    p = cmd_replicates(a.workers) if a.command == "replicates" else cmd_shards()
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
