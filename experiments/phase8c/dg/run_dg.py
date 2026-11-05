"""SIM-DG-1 main run (approved 2026-11-05).

Spec: R2.1 section 3 and R2.2 sections 2 (M principle), 4 (Q14 categories), 5.
Writes only experiments/phase8c/v2_4_diag_record.json (categories, flags, intervals)
and a schema-check result. No intermediate raw values are written to any file.
Progress lines printed to stdout carry identifiers and status words only.
"""

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path
from statistics import NormalDist

import numpy as np
import scipy

from . import forbidden_check, schema
from . import kernels as K
from . import seeds as SD
from . import stats as ST

REPO = Path(__file__).resolve().parents[3]
DG_DIR = Path(__file__).resolve().parent
APPROVALS = REPO / "experiments" / "phase8c" / "sim_approvals.json"
RECORD = REPO / "experiments" / "phase8c" / "v2_4_diag_record.json"
SCHEMA_RESULT = DG_DIR / "logs" / "schema_check.json"
LOCK_FILE = DG_DIR / "env_lock.txt"

BASE_COMMIT = "cdd2dcb"
SPEC_FILES = (
    ("r2_1", "reports/phase8c_sim_v2_3_defect_resolution_design_r2_1.md"),
    ("r2_2", "reports/phase8c_sim_v2_3_defect_resolution_design_r2_2.md"),
)
CAP_SESSIONS = 6.8e9
CAP_HOURS = 2
INTERNAL_STOP_MIN = 110  # stop early enough to write the record inside the cap
S_GRID = ("4e-5", "2e-5", "1e-5", "5e-6", "2.5e-6")
K21_LEVELS = ("0.001", "0.002")
CROSS_LEVEL = 0.002
LOG2_N = (20, 21, 22, 23)
LOG2_CAT = tuple(range(20, 27))
ACAL_LOG2 = 22
ACAL_TOL = 0.0005  # K4 proposed value, DG-only provisional
WINDOWS = (504, 2016)
MIN_BATCHES_B = 60
MIN_BATCHES_2B = 30
BATCH_TAU_MULT = 50
STAB_LOW, STAB_HIGH = 0.8, 1.25
CONSISTENCY_LEVEL = 0.01
INFOS = ("shared", "different")


class Incomplete(Exception):
    pass


class Budget:
    def __init__(self):
        self.sessions = 0
        self.t0 = time.monotonic()

    def minutes(self):
        return (time.monotonic() - self.t0) / 60.0

    def take(self, n):
        if self.sessions + n > CAP_SESSIONS:
            raise Incomplete("session cap")
        if self.minutes() >= INTERNAL_STOP_MIN:
            raise Incomplete("wall clock cap")
        self.sessions += n


def log(*parts):
    print(" | ".join(str(p) for p in parts), flush=True)


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=REPO, check=True, capture_output=True, text=True
    ).stdout


def lock_text():
    rows = sorted(f"{d.metadata['Name'].lower()}=={d.version}" for d in metadata.distributions())
    return "python==" + platform.python_version() + "\n" + "\n".join(rows) + "\n"


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def spec_hash():
    parts = []
    for tag, path in SPEC_FILES:
        blob = subprocess.run(
            ["git", "show", f"{BASE_COMMIT}:{path}"], cwd=REPO, check=True, capture_output=True
        ).stdout
        parts.append(f"{tag}:{sha256_bytes(blob)}\n")
    return sha256_bytes("".join(parts).encode("utf-8"))


def prechecks():
    spec = spec_hash()
    if spec != SD.SPEC_SHA256:
        raise SystemExit("PRECHECK FAIL: spec hash mismatch")
    entries = json.loads(APPROVALS.read_text(encoding="utf-8"))["entries"]
    entry = [e for e in entries if e.get("item") == "SIM-DG-1"]
    if len(entry) != 1 or entry[0].get("decision") != "approved":
        raise SystemExit("PRECHECK FAIL: approval entry")
    entry = entry[0]
    if entry["spec"]["spec_sha256"] != spec:
        raise SystemExit("PRECHECK FAIL: approval spec hash")
    supp = entry["supplementary_conditions_verbatim"].encode("utf-8")
    if sha256_bytes(supp) != entry["supplementary_conditions_sha256"]:
        raise SystemExit("PRECHECK FAIL: supplementary conditions hash")
    if git("status", "--porcelain").strip():
        raise SystemExit("PRECHECK FAIL: working tree not clean")
    if LOCK_FILE.read_text(encoding="utf-8") != lock_text():
        raise SystemExit("PRECHECK FAIL: dependency lock differs")
    if forbidden_check.check_package(DG_DIR):
        raise SystemExit("PRECHECK FAIL: forbidden static check")
    if any(m.startswith("soxl") for m in sys.modules):
        raise SystemExit("PRECHECK FAIL: project module imported")
    return {
        "spec_sha256": spec,
        "supplementary_sha256": entry["supplementary_conditions_sha256"],
        "code_commit": git("rev-parse", "HEAD").strip(),
        "dg_tree_hash": git("rev-parse", "HEAD:experiments/phase8c/dg").strip(),
        "kernel_file_hashes": {
            "experiments/phase8c/dg/kernels.py": sha256_bytes((DG_DIR / "kernels.py").read_bytes())
        },
        "env_lock_sha256": sha256_bytes(LOCK_FILE.read_bytes()),
    }


def calibrate_a(pid, proc, budget):
    n = 2**ACAL_LOG2 + 3
    budget.take(n)
    z, r = K.gen_latent(SD.rng_for("acal", pid), n, proc)
    lo, hi = math.log(1e-5), math.log(0.5)
    a = None
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        mean_pi = float(K.event_prob(K.q_values(z, r, math.exp(mid), proc)).mean())
        if mean_pi < proc["rate"]:
            lo = mid
        else:
            hi = mid
        a = math.exp(0.5 * (lo + hi))
    ok = abs(float(K.event_prob(K.q_values(z, r, a, proc)).mean()) - proc["rate"]) <= ACAL_TOL
    return a, ("OK" if ok else "FAILED_SETUP")


def first_crossing(curve, level):
    for i in range(1, len(curve)):
        if curve[i] >= level:
            return i
    return None


def grid_mid(family, i):
    g = K.DG2_GRID[family]
    if family in ("F1", "F2"):
        return math.sqrt(g[i - 1] * g[i])
    return 0.5 * (g[i - 1] + g[i])


def run_dg2(pid, proc, a, pred, info, budget):
    n = 2**20
    budget.take(n + 3)
    pi, pn, pc = K.build_base(SD.rng_for("dg2", pid, info), n, proc, a, pred, info)
    base_new = float(((pn - pi) ** 2).mean())
    base_comp = float(((pc - pi) ** 2).mean())
    curves = {}
    for side, p, base in (("new", pn, base_new), ("comp", pc, base_comp)):
        for f in K.FAMILIES:
            curves[(side, f)] = [
                float(((K.distort(p, f, s, proc["rate"]) - pi) ** 2).mean()) - base
                for s in K.DG2_GRID[f]
            ]
    out = {"monotone": {}, "levels": {}}
    for f in K.FAMILIES:
        out["monotone"][f] = {
            side: bool(
                all(
                    b > c
                    for c, b in zip(curves[(side, f)][:-1], curves[(side, f)][1:], strict=True)
                )
            )
            for side in ("new", "comp")
        }
    cross_strengths = {}
    for lev in K21_LEVELS:
        lv = float(lev)
        pairs = {}
        for f1, f2 in K.CROSS_PAIRS:
            i1 = first_crossing(curves[("new", f1)], lv)
            i2 = first_crossing(curves[("comp", f2)], lv)
            pairs[f"{f1}-{f2}"] = {
                "exists": i1 is not None and i2 is not None,
                "new_interval": i1,
                "comp_interval": i2,
            }
            if lv == CROSS_LEVEL and i1 is not None and i2 is not None:
                cross_strengths[(f1, f2)] = (grid_mid(f1, i1), grid_mid(f2, i2))
        out["levels"][lev] = pairs
    del pi, pn, pc, curves
    return out, cross_strengths


def unit_g(spec, rng, n, proc, a, pred, info):
    kind = spec["kind"]
    rate = proc["rate"]
    if kind == "D2":
        pi, pn, pc = K.build_base(rng, n, proc, a, pred, info, shift_window=spec["window"])
    else:
        pi, pn, pc = K.build_base(rng, n, proc, a, pred, info)
    if kind == "D0":
        g = K.truth_terms(K.distort(pc, spec["family"], spec["strength"], rate), pn, pi)
    elif kind == "D1":
        half = K.window_second_half(n, spec["window"])
        pt = np.where(half, K.distort(pc, spec["family"], spec["strength"], rate), pc)
        g = K.truth_terms(pt, pn, pi)
    elif kind == "D2":
        g = K.truth_terms(pc, pn, pi)
    else:  # CROSS
        g = K.truth_terms(
            K.distort(pc, spec["f2"], spec["s2"], rate),
            K.distort(pn, spec["f1"], spec["s1"], rate),
            pi,
        )
    if kind in ("D1", "D2"):
        g = g[: (n // spec["window"]) * spec["window"]]
    return g


def eval_unit(uid, spec, pid, proc, a, pred, info, budget):
    """Return an in-memory dict (never written to file)."""
    res = {"degenerate": False, "unresolved": False}
    for log2n in LOG2_N:
        n = 2**log2n
        budget.take(2 * (n + 3))
        tag = f"N2^{log2n}"
        g1 = unit_g(spec, SD.rng_for("dg1", pid, info, uid, "pop1", tag), n, proc, a, pred, info)
        g2 = unit_g(spec, SD.rng_for("dg1", pid, info, uid, "pop2", tag), n, proc, a, pred, info)
        res["log2n"] = log2n
        if np.ptp(g1) == 0.0 and np.ptp(g2) == 0.0:
            res["degenerate"] = True
            return res
        tau = ST.iact_geyer(g1)
        if spec["kind"] in ("D1", "D2"):
            w = spec["window"]
            b = math.ceil(BATCH_TAU_MULT * tau / w) * w
        else:
            b = ST.pow2_at_least(BATCH_TAU_MULT * tau)
        if g1.size // b >= MIN_BATCHES_B and g1.size // (2 * b) >= MIN_BATCHES_2B:
            break
        if log2n == LOG2_N[-1]:
            res["unresolved"] = True
            break
    se1, _ = ST.batch_se(g1, b)
    se2, _ = ST.batch_se(g2, b)
    se1b, _ = ST.batch_se(g1, 2 * b)
    se2b, _ = ST.batch_se(g2, 2 * b)
    stable = all(
        s is not None and sb is not None and s > 0 and STAB_LOW <= sb / s <= STAB_HIGH
        for s, sb in ((se1, se1b), (se2, se2b))
    )
    res["stable"] = stable
    if se1 and se2:
        res["z"] = (float(g1.mean()) - float(g2.mean())) / math.sqrt(se1**2 + se2**2)
        res["lrv"] = 0.5 * (se1**2 * g1.size + se2**2 * g2.size)
    else:
        res["z"] = None
        res["lrv"] = None
    del g1, g2
    return res


def category(lrv, s):
    need = lrv / (s * s)
    for k in LOG2_CAT:
        if 2.0**k >= need:
            return f"2^{k}"
    return ">2^26"


def chi2_quantile(p, k):
    zq = NormalDist().inv_cdf(p)
    return k * (1 - 2 / (9 * k) + zq * math.sqrt(2 / (9 * k))) ** 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-lock", action="store_true")
    args = ap.parse_args()
    if args.write_lock:
        LOCK_FILE.write_text(lock_text(), encoding="utf-8")
        print("lock written")
        return
    hashes = prechecks()
    log("PRECHECKS", "PASS")
    budget = Budget()
    procs = K.load_processes()
    record = {
        "item": "SIM-DG-1",
        "schema_version": "dg-record-1",
        "spec": {
            "spec_sha256": hashes["spec_sha256"],
            "base_commit": BASE_COMMIT,
            "s_grid": list(S_GRID),
            "k21_levels": list(K21_LEVELS),
            "n_categories": [f"2^{k}" for k in LOG2_CAT] + [">2^26"],
            "dg2_grid_id": K.DG2_GRID_ID,
            "cross_pairs_new_comp": [f"{a}-{b}" for a, b in K.CROSS_PAIRS],
            "d1_d2_onset": "window midpoint n/2 (DG-only)",
            "thresholds": {
                "min_batches_b": MIN_BATCHES_B,
                "min_batches_2b": MIN_BATCHES_2B,
                "batch_tau_multiplier": BATCH_TAU_MULT,
                "stability_low": STAB_LOW,
                "stability_high": STAB_HIGH,
                "consistency_level": CONSISTENCY_LEVEL,
            },
            "lrv_summary_rule": "category from the max-variance unit per (process, information)",
        },
        "approval": {"supplementary_conditions_sha256": hashes["supplementary_sha256"]},
        "code": {
            "code_commit": hashes["code_commit"],
            "dg_tree_hash": hashes["dg_tree_hash"],
            "kernel_file_hashes": hashes["kernel_file_hashes"],
            "env_lock_sha256": hashes["env_lock_sha256"],
            "python": "python " + platform.python_version(),
            "numpy": "numpy " + np.__version__,
            "scipy": "scipy " + scipy.__version__,
        },
        "provisional_dg_only_values": {
            "K4_a_calibration_tolerance": ACAL_TOL,
            "U14": "proposed_clarifications of sim_plan_v2_3.json processes.regime_switching",
        },
        "caps": {
            "max_generated_sessions": CAP_SESSIONS,
            "max_wall_clock_hours": CAP_HOURS,
            "internal_stop_minutes": INTERNAL_STOP_MIN,
        },
        "status": "DG_INCOMPLETE",
        "incomplete_reason": None,
        "a_calibration": {},
        "dg2": {},
        "dg1": {},
        "dg1_global": {},
    }
    z_all = []
    try:
        cal = {}
        for pid, proc in procs.items():
            a, st = calibrate_a(pid, proc, budget)
            record["a_calibration"][pid] = st
            cal[pid] = (a, K.Predictor(proc, a))
            log("ACAL", pid, st)
        cross = {}
        for pid, proc in procs.items():
            a, pred = cal[pid]
            for info in INFOS:
                out, cs = run_dg2(pid, proc, a, pred, info, budget)
                record["dg2"][f"{pid}|{info}"] = out
                cross[(pid, info)] = cs
                log("DG2", pid, info, "done")
        for pid, proc in procs.items():
            a, pred = cal[pid]
            for info in INFOS:
                key = f"{pid}|{info}"
                units = []
                for f in K.FAMILIES:
                    for j, s in enumerate(K.DG1_STRENGTHS[f]):
                        units.append(
                            (f"D0|{f}|s{j + 1}", {"kind": "D0", "family": f, "strength": s})
                        )
                results = {}
                flags = {"units_cross_unreachable": 0}
                for uid, spec in units:
                    results[uid] = eval_unit(uid, spec, pid, proc, a, pred, info, budget)
                    log("DG1", key, uid, "done")
                d0 = [(u, r) for u, r in results.items() if r.get("lrv") is not None]
                worst = max(d0, key=lambda t: t[1]["lrv"])[0] if d0 else None
                extra = []
                if worst is not None:
                    _, wf, ws = worst.split("|")
                    wspec = dict(units)[worst]
                    for w in WINDOWS:
                        extra.append(
                            (
                                f"D1|w{w}",
                                {
                                    "kind": "D1",
                                    "family": wf,
                                    "strength": wspec["strength"],
                                    "window": w,
                                },
                            )
                        )
                for w in WINDOWS:
                    extra.append((f"D2|w{w}", {"kind": "D2", "window": w}))
                for f1, f2 in K.CROSS_PAIRS:
                    if (f1, f2) in cross[(pid, info)]:
                        s1, s2 = cross[(pid, info)][(f1, f2)]
                        extra.append(
                            (
                                f"CROSS|{f1}-{f2}",
                                {"kind": "CROSS", "f1": f1, "f2": f2, "s1": s1, "s2": s2},
                            )
                        )
                    else:
                        flags["units_cross_unreachable"] += 1
                for uid, spec in extra:
                    results[uid] = eval_unit(uid, spec, pid, proc, a, pred, info, budget)
                    log("DG1", key, uid, "done")
                considered = [r for r in results.values() if not r["degenerate"]]
                unresolved = sum(r["unresolved"] for r in considered)
                lrvs = [r["lrv"] for r in considered if r.get("lrv") is not None]
                if unresolved or not lrvs:
                    cats = {s: "UNRESOLVED" for s in S_GRID}
                else:
                    lmax = max(lrvs)
                    cats = {s: category(lmax, float(s)) for s in S_GRID}
                worst_all = None
                if lrvs:
                    worst_all = max(
                        (u for u, r in results.items() if r.get("lrv") is not None),
                        key=lambda u: results[u]["lrv"],
                    ).split("|")[0]
                for r in considered:
                    if r.get("z") is not None:
                        z_all.append((key, r["z"]))
                record["dg1"][key] = {
                    "n_category_by_s": cats,
                    "worst_unit_class": worst_all,
                    "d1_family_from_d0_worst": worst.split("|")[1] if worst else None,
                    "units_total": len(results) + flags["units_cross_unreachable"],
                    "units_considered": len(considered),
                    "units_degenerate": sum(r["degenerate"] for r in results.values()),
                    "units_long_memory_unresolved": unresolved,
                    "units_stability_fail": sum(not r.get("stable", True) for r in considered),
                    "units_consistency_fail": 0,
                    "units_cross_unreachable": flags["units_cross_unreachable"],
                    "log2_n_max_used": max(r["log2n"] for r in results.values()),
                }
                log("DG1", key, "aggregated")
        record["status"] = "COMPLETE"
    except Incomplete as exc:
        record["incomplete_reason"] = str(exc)
        log("DG_INCOMPLETE", str(exc))
    u = len(z_all)
    if u:
        zcrit = NormalDist().inv_cdf(1 - CONSISTENCY_LEVEL / (2 * u))
        for key, z in z_all:
            if abs(z) > zcrit:
                record["dg1"][key]["units_consistency_fail"] += 1
        record["dg1_global"] = {
            "units_considered": u,
            "chi2_consistency_pass": bool(sum(z * z for _, z in z_all) <= chi2_quantile(0.99, u)),
        }
    for pid in procs:
        for info in INFOS:
            key = f"{pid}|{info}"
            if key not in record["dg1"]:
                record["dg1"][key] = {"n_category_by_s": {s: "NOT_COMPUTED" for s in S_GRID}}
    record["operational"] = {
        "generated_sessions": int(budget.sessions),
        "elapsed_minutes": int(math.ceil(budget.minutes())),
    }
    errors = schema.check(record)
    SCHEMA_RESULT.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_RESULT.write_text(
        json.dumps(
            {"schema_check": "PASS" if not errors else "FAIL", "violations": errors}, indent=1
        )
        + "\n",
        encoding="utf-8",
    )
    if errors:
        log("SCHEMA", "FAIL", len(errors))
        raise SystemExit(2)
    RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log("RECORD", "written", record["status"])


if __name__ == "__main__":
    main()
