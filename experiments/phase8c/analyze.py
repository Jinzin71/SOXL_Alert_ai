"""Phase 8C (approval item A): apply plan P8C-SIM-v1's candidates and selection rule to the
per-replicate statistics written by ``sims.py``. Synthetic results only.

Interpretation fixed before the run: fixed-length rows are judged with no overall event gate
(the plan names none); the sample gate is SIM-5 ("gate" rows). A missing value (no alert, no
slope) fails the criterion that needs it.

Run: .venv/bin/python experiments/phase8c/analyze.py
"""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "sim_plan.json").read_text(encoding="utf-8"))
STAT = [c["name"] for c in PLAN["process"]["stationary_conditions"]]
DRIFT = [c["name"] for c in PLAN["process"]["drift_conditions_reported_only"]]
GOOD = ["G_full", "G_mid"]
LENGTHS = PLAN["statistics"]["evaluation_lengths"]
PASS, FAIL, INS = "PASS", "FAIL", "INSUFFICIENT"


def ok(x):
    return x is not None and np.isfinite(x)


def segs(row, length):
    ev = [int(e) for e in str(row[f"seg{length}_events"]).split(";") if e != ""]
    li = [float(v) for v in str(row[f"seg{length}_lift"]).split(";") if v != ""]
    return list(zip(ev, li, strict=True))


def s7(row, length=252, exclude=False):
    judged, insufficient = [], False
    for ev, lift in segs(row, length):
        if ev < 20:
            insufficient = True
        else:
            judged.append(lift > 1)
    if any(not j for j in judged):
        return FAIL
    if exclude:
        return PASS if judged else INS
    return INS if insufficient or not judged else PASS


def band(lo, hi):
    return lambda r: PASS if ok(r["slope_hat"]) and lo <= r["slope_hat"] <= hi else FAIL


def s5(m, ci):
    def f(r):
        if not ok(r["precision"]):
            return FAIL
        good = r["precision"] >= m * r["base"]
        if ci:
            good = good and ok(r["precdiff_lo"]) and r["precdiff_lo"] > 0
        return PASS if good else FAIL

    return f


def abs_le(key, c):
    return lambda r: PASS if abs(r[key]) <= c else FAIL


def le(key, t):
    return lambda r: PASS if r[key] <= t else FAIL


def within(key, lo, hi):
    return lambda r: PASS if lo <= r[key] <= hi else FAIL


def thr(key, t, strict=True):
    return lambda r: PASS if ok(r[key]) and (r[key] > t if strict else r[key] >= t) else FAIL


CANDIDATES = {
    "S1": [("s1_lo > 0", thr("s1_lo", 0))],
    "S2": [(f"s2_lo > -{d}", thr("s2_lo", -d)) for d in (0.02, 0.03, 0.05, 0.08)],
    "S3": [
        ("bss_lo > 0", thr("bss_lo", 0)),
        ("bss_lo > -0.01", thr("bss_lo", -0.01)),
        ("bss_lo > -0.02", thr("bss_lo", -0.02)),
        ("bss_hat > 0", thr("bss_hat", 0)),
    ],
    "S4a": [(f"|citl_hat| <= {c}", abs_le("citl_hat", c)) for c in (0.02, 0.03, 0.04, 0.05, 0.06)],
    "S4b": [
        (f"slope_hat in [{lo}, {hi}]", band(lo, hi))
        for lo, hi in ((0.85, 1.18), (0.8, 1.25), (0.7, 1.4), (0.6, 1.6), (0.5, 2.0))
    ],
    "S4c": [(f"ece <= {t}", le("ece", t)) for t in (0.04, 0.05, 0.06, 0.07, 0.08, 0.10)],
    "S5": [
        ("precision >= 1.5 base and precdiff_lo > 0", s5(1.5, True)),
        ("precision >= 1.25 base and precdiff_lo > 0", s5(1.25, True)),
        ("precision >= 1.5 base", s5(1.5, False)),
        ("precision >= 1.25 base", s5(1.25, False)),
    ],
    "S6": [
        (f"alert_rate in [{lo}, {hi}]", within("alert_rate", lo, hi))
        for lo, hi in ((0.10, 0.20), (0.075, 0.225), (0.05, 0.25))
    ],
    "S7": [
        ("252-row segments, strict", lambda r: s7(r, 252, False)),
        ("252-row segments, insufficient excluded", lambda r: s7(r, 252, True)),
    ],
}

DRAFT = {
    "S1": thr("s1_lo", 0),
    "S2": thr("s2_lo", -0.03),
    "S3": thr("bss_lo", 0),
    "S4a": lambda r: (
        PASS if ok(r["citl_lo"]) and r["citl_lo"] >= -0.03 and r["citl_hi"] <= 0.03 else FAIL
    ),
    "S4b": lambda r: (
        PASS
        if ok(r["slope_hat"])
        and 0.8 <= r["slope_hat"] <= 1.25
        and ok(r["slope_lo"])
        and r["slope_lo"] <= 1 <= r["slope_hi"]
        else FAIL
    ),
    "S4c": lambda r: PASS if r["ece"] <= 0.05 else FAIL,
    "S5": s5(1.5, True),
    "S6": lambda r: PASS if 0.10 <= r["alert_rate"] <= 0.20 else FAIL,
    "S7": lambda r: s7(r, 126, False),
}


def verdict(statuses):
    if FAIL in statuses:
        return "FAIL"
    if INS in statuses:
        return "INCONCLUSIVE"
    return "PASS"


def load(name):
    with gzip.open(HERE / name, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def rate(rows, fn):
    return float(np.mean([fn(r) == PASS for r in rows])) if rows else float("nan")


def main():
    rows = load("sim_stats.jsonl.gz")
    by = defaultdict(list)
    for r in rows:
        by[
            (r["mode"], r["condition"], r["model"], r["n"] if r["mode"] == "fixed" else "gate")
        ].append(r)

    def group(cond, model, n, mode="fixed"):
        return by[(mode, cond, model, n)]

    out = {"plan_id": PLAN["plan_id"], "n_rows": len(rows)}
    # per-candidate pass rates (stationary + drift), every model
    models = sorted({r["model"] for r in rows})
    table = {}
    for crit, cands in CANDIDATES.items():
        for label, fn in cands:
            for n in LENGTHS:
                for cond in STAT + DRIFT:
                    for m in models:
                        table[f"{crit}|{label}|{n}|{cond}|{m}"] = rate(group(cond, m, n), fn)
    out["pass_rates"] = table

    # selection
    chosen, worst = {}, {}
    for n in LENGTHS:
        for crit, cands in CANDIDATES.items():
            pick = None
            for label, fn in cands:
                w = min(rate(group(c, m, n), fn) for c in STAT for m in GOOD)
                worst[f"{crit}|{label}|{n}"] = w
                if w >= 0.95:
                    pick = label
                    break
            chosen[f"{crit}|{n}"] = pick
    out["worst_case_good_pass"] = worst
    out["chosen"] = chosen

    fns = {c: dict(cands) for c, cands in CANDIDATES.items()}

    def joint_rate(cond, model, n, skip=()):
        g = group(cond, model, n)
        sel = {
            c: fns[c][chosen[f"{c}|{n}"]]
            for c in CANDIDATES
            if c not in skip and chosen[f"{c}|{n}"]
        }
        if len(sel) + len(skip) < len(CANDIDATES):
            return float("nan")
        return float(np.mean([verdict([f(r) for f in sel.values()]) == "PASS" for r in g]))

    joint = {}
    for n in LENGTHS:
        for skip, tag in (((), "all"), (("S4c",), "S4c_report_only")):
            for cond in STAT + DRIFT:
                for m in models:
                    joint[f"{tag}|{n}|{cond}|{m}"] = joint_rate(cond, m, n, skip)
    out["joint_pass"] = joint
    rec = None
    for n in LENGTHS:
        qualified = all(chosen[f"{c}|{n}"] for c in CANDIDATES)
        w = (
            min(joint[f"all|{n}|{c}|{m}"] for c in STAT for m in GOOD)
            if qualified
            else float("nan")
        )
        out[f"joint_worst_good_{n}"] = w
        if qualified and w >= 0.70 and rec is None:
            rec = n
    out["recommended_length"] = rec

    # bad-model check at the recommended length (else at every length, reported)
    def group_rate(cond, model, n, crits):
        g = group(cond, model, n)
        sel = [fns[c][chosen[f"{c}|{n}"]] for c in crits if chosen[f"{c}|{n}"]]
        if len(sel) < len(crits):
            return float("nan")
        return float(np.mean([all(f(r) == PASS for f in sel) for r in g]))

    bad = {}
    for n in LENGTHS:
        for m in (
            "B_over_1.6",
            "B_under_0.6",
            "B_extreme_0.7",
            "B_flat_1.4",
            "B_over_1.3",
            "B_under_0.75",
        ):
            bad[f"S4group|{n}|{m}"] = max(group_rate(c, m, n, ["S4a", "S4b", "S4c"]) for c in STAT)
        bad[f"S1S2|{n}|B_rank"] = max(group_rate(c, "B_rank", n, ["S1", "S2"]) for c in STAT)
        bad[f"S1|{n}|B_none"] = max(group_rate(c, "B_none", n, ["S1"]) for c in STAT)
    out["bad_model_worst_pass"] = bad

    # SIM-5: sample gate with draft-rule precedence
    sim5 = {}
    pick504 = {}
    for c, cands in CANDIDATES.items():
        pick504[c] = chosen[f"{c}|504"] or cands[-1][0]
    out["sim5_candidates_used"] = pick504
    for setname, fset in (
        ("chosen_at_504", {c: fns[c][pick504[c]] for c in CANDIDATES}),
        ("draft", DRAFT),
    ):
        for cond in STAT:
            for m in models:
                g = group(cond, m, "gate", "gate")
                vs, lengths = [], []
                for r in g:
                    st = []
                    for c, f in fset.items():
                        if c != "S7" and not r["gate_ok"]:
                            st.append(INS)
                        else:
                            st.append(f(r))
                    vs.append(verdict(st))
                    lengths.append(r["n"])
                sim5[f"{setname}|{cond}|{m}"] = {
                    "PASS": vs.count("PASS") / len(vs),
                    "FAIL": vs.count("FAIL") / len(vs),
                    "INCONCLUSIVE": vs.count("INCONCLUSIVE") / len(vs),
                    "gate_ok": float(np.mean([r["gate_ok"] for r in g])),
                    "median_length": float(np.median(lengths)),
                }
    out["sim5"] = sim5

    # SIM-6: calibration statistics of calibrated models
    sim6 = {}
    for n in LENGTHS:
        for cond in STAT:
            for m in GOOD + ["G_weak"]:
                g = group(cond, m, n)
                e = np.array([r["ece"] for r in g])
                ci = np.abs([r["citl_hat"] for r in g])
                sl = np.array([r["slope_hat"] for r in g], float)
                sim6[f"{n}|{cond}|{m}"] = {
                    "ece_q50": float(np.quantile(e, 0.5)),
                    "ece_q95": float(np.quantile(e, 0.95)),
                    "abs_citl_q95": float(np.quantile(ci, 0.95)),
                    "slope_q05": float(np.nanquantile(sl, 0.05)),
                    "slope_q95": float(np.nanquantile(sl, 0.95)),
                    "ece_le_indep_null95": float(
                        np.mean([r["ece"] <= r["ece_null95_indep"] for r in g])
                    ),
                    "indep_null95_median": float(np.median([r["ece_null95_indep"] for r in g])),
                }
    out["sim6"] = sim6

    # SIM-7: alert rules
    sim7 = {}
    for n in (504, 1008):
        for cond in STAT + DRIFT:
            for m in GOOD:
                g = group(cond, m, n)
                for rule, rk, pk in (
                    ("H3a", "alert_rate", "precision"),
                    ("H3b", "h3b_rate", "h3b_prec"),
                    ("H3c", "h3c_rate", "h3c_prec"),
                ):
                    ra = np.array([r[rk] for r in g])
                    pr = np.array([r[pk] for r in g], float)
                    lift = np.array([r[pk] / r["base"] for r in g], float)
                    sim7[f"{n}|{cond}|{m}|{rule}"] = {
                        "rate_q05": float(np.quantile(ra, 0.05)),
                        "rate_median": float(np.median(ra)),
                        "rate_q95": float(np.quantile(ra, 0.95)),
                        "in_10_20": float(np.mean((ra >= 0.10) & (ra <= 0.20))),
                        "precision_median": float(np.nanmedian(pr)),
                        "precision_lift_median": float(np.nanmedian(lift)),
                        "no_alert_share": float(np.mean(~np.isfinite(pr))),
                    }
    out["sim7"] = sim7

    # SIM-8: bootstrap 2,000 vs 200 on the same replicates
    s8 = load("sim8_stats.jsonl.gz")
    pairs = defaultdict(dict)
    for r in s8:
        pairs[r["replicate"]][r["boot"]] = r
    agree, diffs = {}, {}
    checks = {
        "S1 s1_lo>0": thr("s1_lo", 0),
        "S2 s2_lo>-0.03": thr("s2_lo", -0.03),
        "S3 bss_lo>0": thr("bss_lo", 0),
        "S5 1.5+CI": s5(1.5, True),
    }
    for k, f in checks.items():
        agree[k] = float(np.mean([f(p["B2000"]) == f(p["B200"]) for p in pairs.values()]))
    for key in ("s1_lo", "s2_lo", "bss_lo", "citl_lo", "slope_lo", "precdiff_lo"):
        d = [
            abs(p["B2000"][key] - p["B200"][key])
            for p in pairs.values()
            if ok(p["B2000"][key]) and ok(p["B200"][key])
        ]
        diffs[key] = {"mean_abs_diff": float(np.mean(d)), "max_abs_diff": float(np.max(d))}
    out["sim8"] = {"decision_agreement": agree, "quantile_diff": diffs, "replicates": len(pairs)}

    (HERE / "sim_results.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print("recommended_length", rec)
    for n in LENGTHS:
        print(
            n,
            {c: chosen[f"{c}|{n}"] for c in CANDIDATES},
            "joint worst good",
            out[f"joint_worst_good_{n}"],
        )


if __name__ == "__main__":
    main()
