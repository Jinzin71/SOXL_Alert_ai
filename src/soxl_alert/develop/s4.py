"""Study S4 driver (decision record 31; config/studies/S4.yaml development_plan).

  comparators R1|R2             comparator alerts on the selection period and the pass comparator
  declare R1|R2 N --config FILE --reason TEXT
                                append the 'declared' line (commit it before running)
  attempt R1|R2 N               run on the selection period, paired against the pass comparator
  select R1|R2                  candidate (passing attempts only) -> experiments/S4/
  quasi R1|R2                   the ONE quasi-independent scoring (committed passing candidate)
  status R1|R2                  attempts so far and the early-stop state

Targets: R1 slope flip, R2 momentum reversal (``labels.regime``). A model alerts at r* with the S2
threshold rule; the comparators (mechanical flat-price projection, simple rules) use the same rule
on their own scores. Data come through ``StudyContext("S4")`` only (approval F); while selecting,
nothing after 2023-12-29 is read.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import tiers as TI
from soxl_alert.config import PROJECT_ROOT, load_config
from soxl_alert.develop import attempts as AT
from soxl_alert.develop import run as S2
from soxl_alert.develop import wf
from soxl_alert.develop.s3 import block_bootstrap_diff
from soxl_alert.features.extra import build_extra_features
from soxl_alert.features.regime import (
    NULL_SCORES,
    build_regime_features,
    r2_null_scores,
    simple_rule_scores,
)
from soxl_alert.labels import regime as RL
from soxl_alert.optimize import nested as N
from soxl_alert.optimize.calibration import SIMPLEST_FIRST
from soxl_alert.optimize.targets import Target, TargetRows
from soxl_alert.study import gitutil
from soxl_alert.study.config import load_study
from soxl_alert.study.context import StudyContext
from soxl_alert.study.errors import StudyRefused

ROOT = PROJECT_ROOT
STUDY = "S4"
OUT = Path("experiments/S4")
REL = "experiments/S4/attempts.jsonl"
TARGETS = ("R1", "R2")
HORIZON = {"R1": RL.R1_HORIZON, "R2": RL.R2_HORIZON}
MECH_SCORES = ("mech_margin", "mech_margin_raw")  # tie -> the first
MECH_FLAG = "mech_flip"
RULES = ("rule_cross", "rule_div")  # tie -> the first
R2_COMPARATOR_MODES = ("best_simple_rule", "best_of_rules_and_null")
STATES = {
    "R1": {1.0: "up_to_down", -1.0: "down_to_up"},
    "R2": {1.0: "after_rise", -1.0: "after_fall"},
}
LIMITATION = (
    "2024-01-02..2026-11-03: fourth use (T7 evaluation, S2 quasi-independent test, live-briefing "
    "reproduction and reference table); not independent evidence; T7 verdict unchanged"
)


def plan(root=ROOT) -> dict:
    return load_study(root, STUDY).raw["development_plan"]


def dump(path: Path, obj) -> str:
    return S2.dump(path, obj)


def code_tree(root=ROOT) -> str:
    return gitutil.git(root, "rev-parse", "HEAD:src/soxl_alert").stdout.strip()


# ----------------------------------------------------------------------------- data
@dataclass
class Loaded:
    rows: TargetRows
    state: np.ndarray  # per target row: R1 s(t) (+1 / -1), R2 sign of the past return
    X: pd.DataFrame  # every feature column, aligned with the rows
    comp: pd.DataFrame  # comparator scores, aligned with the rows
    folds: list[N.OuterFold]
    specs: list


def dataset(root, cap: dt.date):
    """The only data read of this module: the firewall dataset, read to ``cap``."""
    return StudyContext(root, STUDY).development_dataset(load_config(), cap)


def rows_for(lab: pd.DataFrame, index, target: str, cap: dt.date, warmup: int):
    key = target.lower()
    y_all = lab[f"{key}__y"]
    t1 = pd.to_datetime(lab[f"{key}__t1"])
    pos = np.arange(len(index))
    keep = (pos >= warmup) & y_all.notna().to_numpy() & (t1 <= pd.Timestamp(cap)).to_numpy()
    idx = index[keep]
    h = HORIZON[target]
    if target == "R1":
        lead = lab["r1__first"].loc[idx].fillna(float(h))
    else:
        lead = pd.Series(float(h), index=idx)
    rows = TargetRows(
        Target(f"S4-{target}", f"s4_{key}", h, "any"),
        idx,
        y_all.loc[idx].astype(int).to_numpy(),
        lab[f"{key}__t1"].loc[idx],
        None,
        lead,
    )
    return rows, lab[f"{key}__state"].loc[idx].to_numpy(dtype=float)


def prepare(ds, p: dict, target: str, period: str, cfg: dict) -> Loaded:
    """Features, target rows, comparator scores and folds from a dataset (no file access)."""
    role = p["roles"][period]
    cap = dt.date.fromisoformat(str(role["label_outcome_max"]))
    extra, xspecs = build_extra_features(ds.prices)
    reg, rspecs = build_regime_features(ds.prices, cfg["indicators"]["chart"])
    feats = ds.features.join(extra).join(reg)
    specs = [*ds.specs, *xspecs, *rspecs]
    lab = RL.regime_labels(ds.prices)
    rows, state = rows_for(lab, feats.index, target, cap, int(cfg["indicators"]["warmup_sessions"]))
    comp = simple_rule_scores(
        ds.prices["close"],
        feats["bear_div_20"],
        feats["bull_div_20"],
        state=lab[f"{target.lower()}__state"],
    )
    if target == "R1":
        comp = comp.join(reg[[*MECH_SCORES, MECH_FLAG]])
    else:
        comp = comp.join(r2_null_scores(ds.prices["close"], state=lab["r2__state"]))
    X = N.aligned(feats, rows)
    folds = N.nested_folds(rows, list(role["outer_years"]), int(p["inner_years"]))
    for of in folds:
        if rows.t1.iloc[of.train].max() >= rows.index[of.test[0]]:
            raise AssertionError(f"outer {of.year}: training labels reach the outer year")
    if pd.to_datetime(rows.t1).max() > pd.Timestamp(cap) or X.index.max() > pd.Timestamp(cap):
        raise AssertionError("rows pass the period cap")
    return Loaded(rows, state, X, comp.loc[rows.index], folds, specs)


def load(root, p: dict, target: str, period: str) -> Loaded:
    cap = dt.date.fromisoformat(str(p["roles"][period]["label_outcome_max"]))
    return prepare(dataset(root, cap), p, target, period, load_config())


# ----------------------------------------------------------------------------- comparators
def score_alerts(score: np.ndarray, folds, r: float) -> list[wf.FoldOut]:
    """Alerts of a comparator score with the model's rule: threshold t(r) from the score on the
    inner test rows of each outer year; a NaN score never alerts."""
    score = np.asarray(score, dtype=float)
    out = []
    for of in folds:
        ref = score[wf.reference_positions(of)]
        ref = ref[~np.isnan(ref)]
        thr = TI.threshold(ref, r) if len(ref) else math.inf
        s = score[of.test]
        alerts = np.nan_to_num(s, nan=-np.inf) >= thr
        out.append(wf.FoldOut(of.year, of.test, s, thr, alerts, int(len(ref)), {}))
    return out


def flag_alerts(flag: np.ndarray, folds) -> list[wf.FoldOut]:
    """A 0/1 forecast used as it is (its own alert rate)."""
    flag = np.asarray(flag, dtype=float)
    out = []
    for of in folds:
        ref = flag[wf.reference_positions(of)]
        rate = float(np.nanmean(ref)) if (~np.isnan(ref)).any() else float("nan")
        s = flag[of.test]
        info = {"reference_rate": rate}
        out.append(wf.FoldOut(of.year, of.test, s, 0.5, s == 1, int(len(ref)), info))
    return out


def comparator_folds(L: Loaded, target: str, r: float) -> dict[str, list[wf.FoldOut]]:
    out = {}
    if target == "R1":
        for name in MECH_SCORES:
            out[name] = score_alerts(L.comp[name].to_numpy(), L.folds, r)
        out[MECH_FLAG] = flag_alerts(L.comp[MECH_FLAG].to_numpy(), L.folds)
    for name in RULES if target == "R1" else (*RULES, *NULL_SCORES):
        out[name] = score_alerts(L.comp[name].to_numpy(), L.folds, r)
    return out


def pick_comparator(
    target: str, metrics: dict[str, dict], min_alert_days: int, mode: str = "best_simple_rule"
) -> str:
    """The comparator an attempt must beat. R1: the mechanical score variant with the higher
    precision. R2: among the scores with enough alert days the highest precision, taken from the
    simple rules (``best_simple_rule``) or from the simple rules and the random-walk null scores
    (``best_of_rules_and_null``); ``mode`` is the plan's ``targets.R2.comparator``."""
    if target == "R1":
        names = MECH_SCORES
    elif mode == "best_simple_rule":
        names = RULES
    elif mode == "best_of_rules_and_null":
        names = (*RULES, *NULL_SCORES)
    else:
        raise StudyRefused(f"unknown R2 comparator mode {mode!r}")
    ok = [
        n
        for n in names
        if n in metrics
        and np.isfinite(metrics[n]["precision"])
        and (target == "R1" or metrics[n]["alert_days"] >= min_alert_days)
    ]
    if not ok:
        raise StudyRefused(f"{target}: no eligible comparator among {names}")
    return max(ok, key=lambda n: (metrics[n]["precision"], -names.index(n)))


def pooled(folds: list[wf.FoldOut]) -> dict[str, np.ndarray]:
    return {
        "test": np.concatenate([f.test for f in folds]),
        "alerts": np.concatenate([f.alerts for f in folds]).astype(bool),
        "years": np.concatenate([np.full(len(f.test), f.year) for f in folds]),
        "score": np.concatenate([f.score for f in folds]).astype(float),
    }


# ----------------------------------------------------------------------------- scoring
def pass_rule_for(p: dict, target: str) -> dict:
    """The plan's pass rule with the target's bootstrap block (addendum 3: R1 20, R2 40)."""
    rule = dict(p["pass_rule"])
    bs = dict(rule["bootstrap"])
    bs["block"] = int(bs.get("block_by_target", {}).get(target, bs["block"]))
    rule["bootstrap"] = bs
    return rule


def paired(y, years, a0, a1, rule: dict) -> dict:
    """Attempt alerts ``a1`` against comparator alerts ``a0`` on the same rows: pooled precision
    difference, the year count and the paired block-bootstrap interval. With
    ``ci90_lower_above_zero`` (decision record 31 addendum 3) the interval's lower end must also
    be above 0; without an interval (one side never alerts) nothing passes."""
    y, years = np.asarray(y, int), np.asarray(years)
    a0, a1 = np.asarray(a0, bool), np.asarray(a1, bool)
    m0, m1 = wf.metrics(y, a0), wf.metrics(y, a1)
    per = {}
    for yr in sorted(set(years.tolist())):
        s = years == yr
        b, t = wf.metrics(y[s], a0[s]), wf.metrics(y[s], a1[s])
        both = b["alert_days"] > 0 and t["alert_days"] > 0
        per[str(yr)] = {
            "comparator": b["precision"],
            "attempt": t["precision"],
            "diff": (t["precision"] - b["precision"]) if both else None,
            "positive": bool(both and t["precision"] > b["precision"]),
            "comparator_alerts": b["alert_days"],
            "attempt_alerts": t["alert_days"],
        }
    delta = m1["precision"] - m0["precision"]
    pos = sum(v["positive"] for v in per.values())
    bs = rule["bootstrap"]
    need_ci = bool(rule.get("ci90_lower_above_zero", False))
    ci = None
    if a0.any() and a1.any():
        ci = block_bootstrap_diff(y, a1, a0, bs["block"], bs["reps"], bs["seed"])
    return {
        "comparator": m0,
        "attempt": m1,
        "delta": delta,
        "ci90": ci,
        "years": per,
        "positive_years": pos,
        "passed": bool(
            np.isfinite(delta)
            and delta >= rule["delta_min"]
            and pos >= rule["positive_years_min"]
            and (not need_ci or (ci is not None and ci["lo90"] > 0))
        ),
        "rule": f"delta >= {rule['delta_min']} and positive years >= "
        f"{rule['positive_years_min']} of {rule['of_years']}"
        + (f" and 90% interval lower end > 0 (block {bs['block']})" if need_ci else ""),
    }


def by_state(y, alerts, state, target: str) -> dict:
    y, a, st = np.asarray(y, int), np.asarray(alerts, bool), np.asarray(state, float)
    return {name: wf.metrics(y[st == v], a[st == v]) for v, name in STATES[target].items()}


def rank_corr(a, b, years) -> dict:
    """Spearman correlation of two scores, within outer years (each year has its own model):
    per year, and pooled over the within-year percentile ranks."""
    a, b, years = np.asarray(a, float), np.asarray(b, float), np.asarray(years)
    per, ra, rb = {}, [], []
    for yr in sorted(set(years.tolist())):
        m = (years == yr) & ~np.isnan(a) & ~np.isnan(b)
        if m.sum() < 3:
            continue
        pa, pb = pd.Series(a[m]).rank(pct=True), pd.Series(b[m]).rank(pct=True)
        per[str(yr)] = float(pa.corr(pb))
        ra.append(pa.to_numpy())
        rb.append(pb.to_numpy())
    pool = float(np.corrcoef(np.concatenate(ra), np.concatenate(rb))[0, 1]) if ra else float("nan")
    return {"pooled": pool, "by_year": per}


def run_model(L: Loaded, cfgm: dict, out_dir: Path):
    """The S2 search and outer step; also returns each outer year's inner out-of-fold reference
    scores (for the matched-rate report)."""
    refs: dict[int, np.ndarray] = {}

    def choose(of):
        spec, ev, info = wf.search(
            L.X,
            L.rows.y,
            of,
            L.specs,
            cfgm,
            int(cfgm["seed"]) + of.year,
            out_dir / "trials" / f"outer_{of.year}.csv",
        )
        refs[of.year] = ev["oof"][~np.isnan(ev["oof"])]
        return spec, ev, info

    out = wf.run_model(
        L.rows, L.X, L.folds, float(cfgm["r_star"]), choose, cfgm["calibration_methods"]
    )
    return out, refs


def matched_rate(L: Loaded, model: list[wf.FoldOut], refs: dict, flag: list[wf.FoldOut]) -> dict:
    """The model at the mechanical forecast's alert rate: each outer year's threshold is the
    reference quantile at the forecast's share of the reference rows."""
    alerts = []
    for f, g in zip(model, flag, strict=True):
        q = g.info["reference_rate"]
        thr = TI.threshold(refs[f.year], q) if np.isfinite(q) and q > 0 else math.inf
        alerts.append(f.score >= thr)
    test = np.concatenate([f.test for f in model])
    y = L.rows.y[test]
    return {
        "model": wf.metrics(y, np.concatenate(alerts)),
        "mech_flip": wf.metrics(y, pooled(flag)["alerts"]),
    }


def brier_pooled(folds: list[wf.FoldOut], key: str) -> float:
    n = np.array([len(f.test) for f in folds], float)
    b = np.array([f.info[key] for f in folds], float)
    return float((n * b).sum() / n.sum())


def score_run(L: Loaded, target: str, p: dict, cfgm: dict, name: str, tried, refs, cf, out_dir):
    """Everything reported for one model run against the comparators ``cf``."""
    r = pooled(tried)
    y = L.rows.y[r["test"]]
    state = L.state[r["test"]]
    c = pooled(cf[name])
    if not np.array_equal(c["test"], r["test"]):
        raise AssertionError("comparator and attempt are not scored on the same rows")
    out = {
        "pass_comparator": name,
        "paired": paired(y, r["years"], c["alerts"], r["alerts"], pass_rule_for(p, target)),
        "versus": {},
        "selection": wf.period_metrics(L.rows, tried),
        "by_state": by_state(y, r["alerts"], state, target),
    }
    for k, folds in cf.items():
        m = wf.metrics(y, pooled(folds)["alerts"])
        out["versus"][k] = {
            "precision": m["precision"],
            "alert_days": m["alert_days"],
            "alert_rate": m["alert_rate"],
            "false_alarms_per_year": m["false_alarms_per_year"],
            "delta": out["paired"]["attempt"]["precision"] - m["precision"],
            "by_state": by_state(y, pooled(folds)["alerts"], state, target),
        }
    if target == "R1":
        mech = pooled(cf[MECH_SCORES[0]])
        shared = int((r["alerts"] & mech["alerts"]).sum())
        out["r1"] = {
            "rank_corr": rank_corr(r["score"], mech["score"], r["years"]),
            "overlap": {
                "shared_alert_days": shared,
                "share_of_model_alerts": shared / r["alerts"].sum() if r["alerts"].any() else None,
                "share_of_mech_alerts": shared / mech["alerts"].sum()
                if mech["alerts"].any()
                else None,
            },
            "matched_rate": matched_rate(L, tried, refs, cf[MECH_FLAG]),
            "increment": increment(L, p, cfgm, out_dir),
        }
    else:
        acc = float((r["alerts"].astype(int) == y).mean())
        base = float(y.mean())
        out["r2"] = {
            "model": {
                "accuracy": acc,
                "brier_raw": brier_pooled(tried, "brier_raw"),
                "brier_calibrated": brier_pooled(tried, "brier_cal"),
            },
            "always_no_reversal": {"accuracy": 1 - base, "brier": base},
            "delta_vs_random_walk_null": out["paired"]["attempt"]["precision"]
            - max(out["versus"][k]["precision"] for k in NULL_SCORES),
            "note": "an attempt above the simple rules but not above the random-walk null by the "
            "pass margin has learned the threshold arithmetic, not a reversal",
        }
    return out


def increment(L: Loaded, p: dict, cfgm: dict, out_dir: Path) -> dict:
    """R1 companion runs (never candidates): the attempt's settings with the ``mech`` group only,
    and with the attempt's groups plus ``mech``. Increment = the second minus the first."""
    try:
        only_cfg = {**cfgm, "groups": [], "extra_groups": ["mech"]}
        plus_cfg = {**cfgm, "extra_groups": [*cfgm.get("extra_groups", []), "mech"]}
        only, _ = run_model(L, only_cfg, out_dir / "mech_only")
        plus, _ = run_model(L, plus_cfg, out_dir / "plus_mech")
        a, b = pooled(only), pooled(plus)
        y = L.rows.y[a["test"]]
        return {
            "mech_only": wf.period_metrics(L.rows, only),
            "attempt_plus_mech": wf.period_metrics(L.rows, plus),
            "paired": paired(y, a["years"], a["alerts"], b["alerts"], pass_rule_for(p, "R1")),
            "note": "report only; 'comparator' in 'paired' is the mech-only model",
        }
    except Exception as e:  # a companion failure does not fail the attempt
        return {"error": f"{type(e).__name__}: {e}"}


# ----------------------------------------------------------------------------- attempt rules
def validate_config(cfgm: dict, p: dict, target: str) -> None:
    sp, fg = p["attempt_space"], p["feature_groups"]
    bad = []
    if cfgm.get("label") != target:
        bad.append("label must be the target")
    fam = cfgm.get("families") or []
    if not fam or not set(fam) <= set(sp["families"]):
        bad.append("families")
    groups, extra = cfgm.get("groups", []), cfgm.get("extra_groups", [])
    if not set(groups) <= set(fg["standard"]) or not set(extra) <= set(fg["extra"]):
        bad.append("groups (the mech group is companion-only)")
    if not groups and not extra:
        bad.append("no feature group")
    cal = cfgm.get("calibration_methods") or []
    if not cal or not set(cal) <= set(SIMPLEST_FIRST) & set(sp["calibration_methods"]):
        bad.append("calibration")
    trials = cfgm.get("trials")
    if not isinstance(trials, int) or not 1 <= trials <= sp["trials_max"]:
        bad.append("trials")
    if cfgm.get("startup_trials") != sp["startup_trials"]:
        bad.append("startup_trials")
    if cfgm.get("objective") not in sp["objectives"]:
        bad.append("objective")
    if cfgm.get("stability_penalty") != sp["stability_penalty"]:
        bad.append("stability_penalty")
    if cfgm.get("r_star") != p["r_star"]:
        bad.append("r_star")
    if not isinstance(cfgm.get("seed"), int):
        bad.append("seed")
    if bad:
        raise StudyRefused(f"attempt configuration outside the plan: {bad}")


def status(root, target: str) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for e in AT.entries(root, REL):
        if e.get("target") != target:
            continue
        n = int(e["n"])
        if e["phase"] == "declared":
            if n in out or (out and n != max(out) + 1) or (not out and n != 1):
                raise StudyRefused(f"{target}: attempt {n} declared out of order")
            if out and out[max(out)]["result"] is None:
                raise StudyRefused(f"{target}: attempt {n} declared before {max(out)} has a result")
            out[n] = {"declared": e, "result": None}
        elif e["phase"] == "result":
            if n not in out or out[n]["result"] is not None:
                raise StudyRefused(f"{target}: result {n} without one open declaration")
            out[n]["result"] = e
        else:
            raise StudyRefused(f"unknown phase {e['phase']!r}")
    return out


def early_stop_state(root, target: str) -> dict:
    """S2 rule per target: stop after 3 consecutive attempts (failed ones included) without
    precision > best + 1.645 * sqrt(p(1-p)/alert days of the best)."""
    st = status(root, target)
    best, streak, stopped = None, 0, False
    for n, s in st.items():
        res = s["result"]
        if res is None:
            continue
        sel = res.get("summary") if res["status"] == "COMPLETE" else None
        if sel is not None and not np.isfinite(sel["precision"]):
            sel = None
        if best is None and sel is not None:
            best, streak = (n, sel["precision"], sel["alert_days"]), 0
            continue
        if sel is not None and best is not None:
            if sel["precision"] > best[1] + wf.improvement_margin(best[1], best[2]):
                best, streak = (n, sel["precision"], sel["alert_days"]), 0
                continue
        streak += 1
        if streak >= 3:
            stopped = True
    return {"best": best, "streak": streak, "stopped": stopped, "count": len(st)}


# ----------------------------------------------------------------------------- commands
def cmd_comparators(target: str, root=ROOT) -> Path:
    p = plan(root)
    L = load(root, p, target, "selection")
    cf = comparator_folds(L, target, float(p["r_star"]))
    metrics = {k: wf.period_metrics(L.rows, v) for k, v in cf.items()}
    first = pooled(next(iter(cf.values())))
    y, state = L.rows.y[first["test"]], L.state[first["test"]]
    base = float(y.mean())
    out = {
        "target": target,
        "period": "selection (outer years 2016-2023, label outcome <= 2023-12-29)",
        "rows_first": str(L.rows.index[first["test"][0]].date()),
        "rows_last": str(L.rows.index[first["test"][-1]].date()),
        "rows": int(len(y)),
        "events": int(y.sum()),
        "base_rate": base,
        "base_rate_by_state": {
            name: float(y[state == v].mean()) if (state == v).any() else None
            for v, name in STATES[target].items()
        },
        "pass_comparator": pick_comparator(
            target,
            metrics,
            int(p["comparators"]["simple_rules"]["best_rule_min_alert_days"]),
            str(p["targets"][target]["comparator"]),
        ),
        "comparators": {
            k: metrics[k]
            | {
                "by_state": by_state(y, pooled(v)["alerts"], state, target),
                "thresholds": {str(f.year): f.threshold for f in v},
            }
            for k, v in cf.items()
        },
    }
    if target == "R2":
        out["always_no_reversal"] = {"accuracy": 1 - base, "brier": base}
    path = root / OUT / "selection" / f"comparators_{target}.json"
    dump(path, out)
    return path


def cmd_declare(target: str, n: int, config_path: Path, reason: str, root=ROOT) -> dict:
    p = plan(root)
    cfgm = json.loads(Path(config_path).read_text(encoding="utf-8"))
    validate_config(cfgm, p, target)
    st = status(root, target)
    if st and st[max(st)]["result"] is None:
        raise StudyRefused(f"{target}: attempt {max(st)} has no result yet")
    if early_stop_state(root, target)["stopped"]:
        raise StudyRefused(f"{target}: early stop reached, no further attempts")
    if n > p["budget"]["max_attempts_per_target"]:
        raise StudyRefused(
            f"{target}: budget of {p['budget']['max_attempts_per_target']} attempts reached; "
            "more needs the user's approval"
        )
    if n != len(st) + 1:
        raise StudyRefused(f"{target}: next attempt number is {len(st) + 1}")
    if not gitutil.tree_clean(root):
        raise StudyRefused("commit the code before declaring an attempt")
    return AT.append(
        root,
        {
            "target": target,
            "n": n,
            "phase": "declared",
            "config": cfgm,
            "config_sha256": AT.sha(cfgm),
            "reason": reason,
            "code_commit": gitutil.git(root, "rev-parse", "HEAD").stdout.strip(),
            "code_tree": code_tree(root),
        },
        REL,
    )


def cmd_attempt(target: str, n: int, root=ROOT) -> dict:
    p = plan(root)
    st = status(root, target)
    if n not in st or st[n]["result"] is not None:
        raise StudyRefused(f"{target}: attempt {n} is not declared or already has a result")
    comp_rel = str(OUT / "selection" / f"comparators_{target}.json")
    if not (root / comp_rel).exists() or not gitutil.committed_and_clean(root, comp_rel):
        raise StudyRefused("run and commit the comparators before the first attempt")
    if not gitutil.committed_and_clean(root, REL) or not gitutil.tree_clean(root):
        raise StudyRefused("commit the declaration before running the attempt")
    dec = st[n]["declared"]
    if dec["code_tree"] != code_tree(root):
        raise StudyRefused("code changed since the declaration; declare a new attempt")
    t0 = time.time()
    out_dir = root / OUT / "attempts" / f"{target}{n:02d}"
    try:
        validate_config(dec["config"], p, target)
        L = load(root, p, target, "selection")
        stored = json.loads((root / comp_rel).read_text())
        name = stored["pass_comparator"]
        cf = comparator_folds(L, target, float(p["r_star"]))
        now = wf.period_metrics(L.rows, cf[name])
        was = stored["comparators"][name]
        if (now["hits"], now["alert_days"], now["rows"]) != (
            was["hits"],
            was["alert_days"],
            was["rows"],
        ):
            raise AssertionError("the comparator file does not match the data")
        tried, refs = run_model(L, dec["config"], out_dir)
        scored = score_run(L, target, p, dec["config"], name, tried, refs, cf, out_dir)
        result = {
            "target": target,
            "attempt": n,
            "config_sha256": dec["config_sha256"],
            **scored,
            "simplicity": wf.simplicity_key(tried),
            "folds": [f.to_json() for f in tried],
            "seconds": time.time() - t0,
        }
        sha = dump(out_dir / "result.json", result)
        pr = scored["paired"]
        summary = {
            "precision": pr["attempt"]["precision"],
            "alert_days": pr["attempt"]["alert_days"],
            "hits": pr["attempt"]["hits"],
            "comparator": name,
            "comparator_precision": pr["comparator"]["precision"],
            "delta": pr["delta"],
            "ci90": [pr["ci90"]["lo90"], pr["ci90"]["hi90"]] if pr["ci90"] else None,
            "positive_years": pr["positive_years"],
            "passed": pr["passed"],
        }
        if target == "R1":
            inc = scored["r1"]["increment"]
            summary["increment_over_mech_only"] = (
                inc["paired"]["delta"] if "paired" in inc else None
            )
        else:
            summary["delta_vs_random_walk_null"] = scored["r2"]["delta_vs_random_walk_null"]
        status_, err = "COMPLETE", None
    except Exception as e:  # recorded, never retried silently
        sha, summary, status_, err = None, None, "FAILED", f"{type(e).__name__}: {e}"
    entry = AT.append(
        root,
        {
            "target": target,
            "n": n,
            "phase": "result",
            "status": status_,
            "summary": summary,
            "result_sha256": sha,
            "error": err,
            "seconds": round(time.time() - t0, 1),
        },
        REL,
    )
    entry["early_stop_after"] = early_stop_state(root, target)
    return entry


def cmd_select(target: str, root=ROOT) -> Path:
    st = status(root, target)
    cands = []
    for n, s in st.items():
        r = s["result"]
        if not r or r["status"] != "COMPLETE" or not r["summary"]["passed"]:
            continue
        f = root / OUT / "attempts" / f"{target}{n:02d}" / "result.json"
        if hashlib.sha256(f.read_bytes()).hexdigest() != r["result_sha256"]:
            raise StudyRefused(f"{target}{n}: result file does not match the log")
        res = json.loads(f.read_text())
        cands.append((-r["summary"]["precision"], tuple(res["simplicity"]), n))
    out = {"target": target, "rule": plan(root)["candidate_rule"]}
    if not cands:
        out |= {"status": "NO_CANDIDATE", "candidate": None}
    else:
        n = sorted(cands)[0][2]
        dec, res = st[n]["declared"], st[n]["result"]
        out |= {
            "status": "CANDIDATE",
            "candidate": {
                "attempt": n,
                "config": dec["config"],
                "config_sha256": dec["config_sha256"],
                "result_sha256": res["result_sha256"],
                "pass_comparator": res["summary"]["comparator"],
            },
            "passing_attempts": sorted(c[2] for c in cands),
        }
    path = root / OUT / f"candidate_{target}.json"
    dump(path, out)
    return path


def cmd_quasi(target: str, root=ROOT) -> Path:
    p = plan(root)
    cand_rel = str(OUT / f"candidate_{target}.json")
    res_rel = OUT / "quasi" / f"result_{target}.json"
    if not (root / cand_rel).exists() or not gitutil.committed_and_clean(root, cand_rel):
        raise StudyRefused("the candidate fix must be committed before the quasi-independent test")
    cand = json.loads((root / cand_rel).read_text())
    if cand["status"] != "CANDIDATE":
        raise StudyRefused("no candidate: the quasi-independent test is not run")
    if (root / res_rel).exists() or gitutil.history(root, str(res_rel)):
        raise StudyRefused("the quasi-independent test has already been run (one scoring only)")
    if not gitutil.tree_clean(root):
        raise StudyRefused("commit everything before the quasi-independent test")
    cfgm, name = cand["candidate"]["config"], cand["candidate"]["pass_comparator"]
    L = load(root, p, target, "quasi_independent")
    out_dir = root / OUT / "quasi" / target
    cf = comparator_folds(L, target, float(p["r_star"]))
    tried, refs = run_model(L, cfgm, out_dir)
    scored = score_run(L, target, p, cfgm, name, tried, refs, cf, out_dir)
    cm = scored["selection"]
    comp = wf.period_metrics(L.rows, cf[name])
    above = sorted(k for k, v in scored["versus"].items() if v["precision"] >= cm["precision"])
    out = {
        "target": target,
        "period": "quasi-independent (outer years 2024-2026, label outcome <= 2026-11-03)",
        "limitation": LIMITATION,
        "candidate_attempt": cand["candidate"]["attempt"],
        "candidate": cm,
        "base_rate": cm["base_rate"],
        "comparators": {k: wf.period_metrics(L.rows, v) for k, v in cf.items()},
        **{k: v for k, v in scored.items() if k != "selection"},
        "comparators_at_or_above_the_candidate": above,
        "adoption_recommended": bool(
            cm["precision"] > comp["precision"]
            and cm["false_alarms_per_year"] <= comp["false_alarms_per_year"]
        ),
        "adoption_rule": plan(root)["adoption_recommendation"],
        "candidate_folds": [f.to_json() for f in tried],
    }
    path = root / res_rel
    dump(path, out)
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("comparators", "select", "quasi", "status"):
        s = sub.add_parser(name)
        s.add_argument("target", choices=TARGETS)
    d = sub.add_parser("declare")
    d.add_argument("target", choices=TARGETS)
    d.add_argument("n", type=int)
    d.add_argument("--config", required=True)
    d.add_argument("--reason", required=True)
    a = sub.add_parser("attempt")
    a.add_argument("target", choices=TARGETS)
    a.add_argument("n", type=int)
    args = ap.parse_args(argv)
    if args.cmd == "comparators":
        print(cmd_comparators(args.target))
    elif args.cmd == "declare":
        e = cmd_declare(args.target, args.n, Path(args.config), args.reason)
        print(json.dumps(e, indent=1))
    elif args.cmd == "attempt":
        print(json.dumps(cmd_attempt(args.target, args.n), indent=1, default=S2._jsonable))
    elif args.cmd == "select":
        print(cmd_select(args.target))
    elif args.cmd == "quasi":
        print(cmd_quasi(args.target))
    else:
        print(json.dumps(early_stop_state(ROOT, args.target), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
