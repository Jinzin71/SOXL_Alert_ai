"""Study S3 driver (decision record 25; config/studies/S3.yaml development_plan).

  baseline A|B                      the baseline configuration (S2 attempt 3) and comparators
  declare A|B N --groups g[,g] --reason TEXT
                                    append the 'declared' line (commit it before running)
  attempt A|B N                     run on the selection period, paired against the baseline
  select A|B                        candidate (improved attempts only) -> experiments/S3/
  quasi A|B                         the ONE quasi-independent scoring (committed candidate)

Data come through ``StudyContext("S3")`` only; while selecting, nothing after 2023-12-29 is read.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.config import PROJECT_ROOT, load_config
from soxl_alert.develop import attempts as AT
from soxl_alert.develop import run as S2
from soxl_alert.develop import wf
from soxl_alert.features.extra import GROUPS as NEW_GROUPS
from soxl_alert.features.extra import build_extra_features
from soxl_alert.optimize import nested as N
from soxl_alert.optimize.targets import Target, TargetRows
from soxl_alert.study import gitutil
from soxl_alert.study.config import load_study
from soxl_alert.study.context import StudyContext
from soxl_alert.study.errors import StudyRefused

ROOT = PROJECT_ROOT
OUT = Path("experiments/S3")
REL = "experiments/S3/attempts.jsonl"


def plan(root=ROOT) -> dict:
    return load_study(root, "S3").raw["development_plan"]


def label_of(p, target) -> tuple:
    s, h, d = p["targets"][target]["label"]
    return s, int(h), d


def rows_for(ds, label, cap: dt.date, warmup: int) -> TargetRows:
    s, h, d = label
    lab = ds.labels
    base = f"{s}__h{h}"
    up, down = lab[f"{base}__up"], lab[f"{base}__down"]
    y_all = pd.concat([up, down], axis=1).max(axis=1, skipna=False)
    t1 = pd.to_datetime(lab[f"{base}__t1"])
    pos = np.arange(len(ds.features.index))
    keep = (pos >= warmup) & y_all.notna().to_numpy() & (t1 <= pd.Timestamp(cap)).to_numpy()
    idx = ds.features.index[keep]
    fu, fd = lab.get(f"{base}__first_up"), lab.get(f"{base}__first_down")
    if fu is not None and fd is not None:
        lead = pd.concat([fu.loc[idx], fd.loc[idx]], axis=1).min(axis=1)
    else:
        lead = pd.Series(float(h), index=idx)
    return TargetRows(
        Target(f"S3-{s}", s, h, d),
        idx,
        y_all.loc[idx].astype(int).to_numpy(),
        lab[f"{base}__t1"].loc[idx],
        None,
        lead,
    )


def load(root, p, target, period):
    role = p["roles"][period]
    cap = dt.date.fromisoformat(str(role["label_outcome_max"]))
    cfg = load_config()
    ds = StudyContext(root, "S3").development_dataset(cfg, cap)
    extra, xspecs = build_extra_features(ds.prices)
    feats = ds.features.join(extra)
    specs = [*ds.specs, *xspecs]
    rows = rows_for(ds, label_of(p, target), cap, int(cfg["indicators"]["warmup_sessions"]))
    X = N.aligned(feats, rows)
    folds = N.nested_folds(rows, list(role["outer_years"]), int(p["inner_years"]))
    for of in folds:
        if rows.t1.iloc[of.train].max() >= rows.index[of.test[0]]:
            raise AssertionError(f"outer {of.year}: training labels reach the outer year")
    if period == "selection" and X.index.max() > pd.Timestamp(cap):
        raise AssertionError("selection rows pass the selection cap")
    return ds, rows, X, folds, specs


def config(p, target, extra_groups=()) -> dict:
    c = dict(p["baseline_config"])
    c.pop("note", None)
    c["label"] = list(label_of(p, target))
    if extra_groups:
        c["extra_groups"] = list(extra_groups)
    return c


def code_tree(root=ROOT) -> str:
    return gitutil.git(root, "rev-parse", "HEAD:src/soxl_alert").stdout.strip()


# ----------------------------------------------------------------------------- paired scoring
def pooled(folds: list[wf.FoldOut], rows) -> tuple:
    test = np.concatenate([f.test for f in folds])
    a = np.concatenate([f.alerts for f in folds]).astype(bool)
    g = np.concatenate([np.full(len(f.test), f.year) for f in folds])
    return rows.y[test], a, g, test


def block_bootstrap_diff(y, a1, a0, block=20, reps=2000, seed=20261109) -> dict:
    """Paired non-circular moving-block bootstrap of precision(a1) - precision(a0)."""
    y, a1, a0 = np.asarray(y, int), np.asarray(a1, bool), np.asarray(a0, bool)
    n = len(y)
    nb = math.ceil(n / block)
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n - block + 1, size=(reps, nb))
    idx = (starts[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]
    yy, x1, x0 = y[idx], a1[idx], a0[idx]
    n1, n0 = x1.sum(1), x0.sum(1)
    ok = (n1 > 0) & (n0 > 0)
    d = (x1 & (yy == 1)).sum(1)[ok] / n1[ok] - (x0 & (yy == 1)).sum(1)[ok] / n0[ok]
    return {
        "lo90": float(np.quantile(d, 0.05)),
        "hi90": float(np.quantile(d, 0.95)),
        "reps_used": int(ok.sum()),
        "reps_without_alerts": int((~ok).sum()),
        "block": block,
        "reps": reps,
        "seed": seed,
    }


def paired(rows, base: list[wf.FoldOut], tried: list[wf.FoldOut], p) -> dict:
    y, a0, g, t0 = pooled(base, rows)
    _, a1, _, t1 = pooled(tried, rows)
    if not np.array_equal(t0, t1):
        raise AssertionError("baseline and attempt are not scored on the same rows")
    m0, m1 = wf.metrics(y, a0), wf.metrics(y, a1)
    years = {}
    for yr in sorted(set(g.tolist())):
        s = g == yr
        b, t = wf.metrics(y[s], a0[s]), wf.metrics(y[s], a1[s])
        both = b["alert_days"] > 0 and t["alert_days"] > 0
        years[str(yr)] = {
            "baseline": b["precision"],
            "attempt": t["precision"],
            "diff": (t["precision"] - b["precision"]) if both else None,
            "positive": bool(both and t["precision"] > b["precision"]),
            "baseline_alerts": b["alert_days"],
            "attempt_alerts": t["alert_days"],
        }
    imp = p["improvement"]
    bs = imp["bootstrap"]
    delta = m1["precision"] - m0["precision"]
    pos = sum(v["positive"] for v in years.values())
    return {
        "baseline": m0,
        "attempt": m1,
        "delta": delta,
        "ci90": block_bootstrap_diff(y, a1, a0, bs["block"], bs["reps"], bs["seed"]),
        "years": years,
        "positive_years": pos,
        "improved": bool(delta >= imp["delta_min"] and pos >= imp["positive_years_min"]),
        "rule": f"delta >= {imp['delta_min']} and positive years >= {imp['positive_years_min']}"
        f" of {imp['of_years']}",
    }


def folds_from_json(js) -> list[wf.FoldOut]:
    return [
        wf.FoldOut(
            f["year"],
            np.asarray(f["test"], int),
            np.asarray([np.nan if v is None else v for v in f["score"]], float),
            f["threshold"],
            np.asarray(f["alerts"], bool),
            f["ref_n"],
            f["info"],
        )
        for f in js
    ]


def dump(path: Path, obj) -> str:
    return S2.dump(path, obj)


# ----------------------------------------------------------------------------- commands
def cmd_baseline(target: str, root=ROOT) -> Path:
    p = plan(root)
    r = float(p["r_star"])
    ds, rows, X, folds, specs = load(root, p, target, "selection")
    cfgm = config(p, target)
    out_dir = root / OUT / "selection" / f"baseline_{target}"
    base = S2.run_candidate(rows, X, folds, specs, cfgm, out_dir)
    spec = wf.card_spec(root, X.columns)
    t7 = wf.run_model(
        rows, X, folds, r, lambda of: (spec, N.inner_eval(spec, X, rows.y, of), {}), ["none"]
    )
    rv = wf.run_rule_vol(rows, X, folds, r)
    out = {
        "target": target,
        "label": list(label_of(p, target)),
        "config": cfgm,
        "config_sha256": AT.sha(cfgm),
        "baseline": wf.period_metrics(rows, base),
        "baseline_folds": [f.to_json() for f in base],
        "t7_config_refit": wf.period_metrics(rows, t7),
        "rule_vol": wf.period_metrics(rows, rv),
    }
    if target == "A":
        s2 = json.loads((root / "experiments/S2/attempts/A03/result.json").read_text())
        sel = s2["selection"]
        out["s2_attempt3_reproduced"] = (
            sel["hits"] == out["baseline"]["hits"]
            and sel["alert_days"] == out["baseline"]["alert_days"]
            and sel["rows"] == out["baseline"]["rows"]
        )
    path = root / OUT / "selection" / f"baseline_{target}.json"
    dump(path, out)
    return path


def status(root, target) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for e in AT.entries(root, REL):
        if e.get("target") != target:
            continue
        n = int(e["n"])
        if e["phase"] == "declared":
            if n in out or (out and n != max(out) + 1):
                raise StudyRefused(f"{target}: attempt {n} declared out of order")
            if out and out[max(out)]["result"] is None:
                raise StudyRefused(f"{target}: attempt {n} declared before {max(out)} has a result")
            out[n] = {"declared": e, "result": None}
        else:
            if n not in out or out[n]["result"] is not None:
                raise StudyRefused(f"{target}: result {n} without one open declaration")
            out[n]["result"] = e
    return out


def improved_groups(root, target) -> list[str]:
    out = []
    for s in status(root, target).values():
        r = s["result"]
        if r and r["status"] == "COMPLETE" and r["summary"]["improved"]:
            g = s["declared"]["config"].get("extra_groups", [])
            if len(g) == 1:
                out.append(g[0])
    return out


def cmd_declare(target: str, n: int, groups: list[str], reason: str, root=ROOT) -> dict:
    p = plan(root)
    st = status(root, target)
    if n != len(st) + 1:
        raise StudyRefused(f"{target}: next attempt number is {len(st) + 1}")
    if n > p["budget"]["max_attempts_per_target"]:
        raise StudyRefused(f"{target}: budget of {p['budget']['max_attempts_per_target']} reached")
    if not groups or not set(groups) <= set(NEW_GROUPS):
        raise StudyRefused(f"groups must come from {NEW_GROUPS}")
    if len(groups) > 1:
        imp = improved_groups(root, target)
        if len(imp) < 2 or sorted(groups) != sorted(imp):
            raise StudyRefused("the combined attempt needs >= 2 improved groups, exactly those")
    if not gitutil.tree_clean(root):
        raise StudyRefused("commit the code before declaring an attempt")
    cfgm = config(p, target, groups)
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
    if not gitutil.committed_and_clean(root, REL) or not gitutil.tree_clean(root):
        raise StudyRefused("commit the declaration before running the attempt")
    dec = st[n]["declared"]
    if dec["code_tree"] != code_tree(root):
        raise StudyRefused("code changed since the declaration")
    t0 = time.time()
    out_dir = root / OUT / "attempts" / f"{target}{n:02d}"
    try:
        ds, rows, X, folds, specs = load(root, p, target, "selection")
        base = json.loads((root / OUT / "selection" / f"baseline_{target}.json").read_text())
        tried = S2.run_candidate(rows, X, folds, specs, dec["config"], out_dir)
        pr = paired(rows, folds_from_json(base["baseline_folds"]), tried, p)
        result = {
            "target": target,
            "attempt": n,
            "groups": dec["config"].get("extra_groups"),
            "config_sha256": dec["config_sha256"],
            "paired": pr,
            "selection": wf.period_metrics(rows, tried),
            "simplicity": wf.simplicity_key(tried),
            "folds": [f.to_json() for f in tried],
            "seconds": time.time() - t0,
        }
        sha = dump(out_dir / "result.json", result)
        summary = {
            "precision": pr["attempt"]["precision"],
            "baseline_precision": pr["baseline"]["precision"],
            "delta": pr["delta"],
            "ci90": [pr["ci90"]["lo90"], pr["ci90"]["hi90"]],
            "positive_years": pr["positive_years"],
            "improved": pr["improved"],
            "alert_days": pr["attempt"]["alert_days"],
            "hits": pr["attempt"]["hits"],
        }
        status_, err = "COMPLETE", None
    except Exception as e:  # recorded, never retried silently
        sha, summary, status_, err = None, None, "FAILED", f"{type(e).__name__}: {e}"
    return AT.append(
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


def cmd_select(target: str, root=ROOT) -> Path:
    st = status(root, target)
    cands = []
    for n, s in st.items():
        r = s["result"]
        if not r or r["status"] != "COMPLETE" or not r["summary"]["improved"]:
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
        dec = st[n]["declared"]
        out |= {
            "status": "CANDIDATE",
            "candidate": {
                "attempt": n,
                "config": dec["config"],
                "config_sha256": dec["config_sha256"],
                "result_sha256": st[n]["result"]["result_sha256"],
            },
            "improved_attempts": [c[2] for c in cands],
        }
    path = root / OUT / f"candidate_{target}.json"
    dump(path, out)
    return path


def cmd_quasi(target: str, root=ROOT) -> Path:
    p = plan(root)
    cand_rel = str(OUT / f"candidate_{target}.json")
    res_rel = OUT / "quasi" / f"result_{target}.json"
    if not gitutil.committed_and_clean(root, cand_rel):
        raise StudyRefused("the candidate fix must be committed before the quasi-independent test")
    cand = json.loads((root / cand_rel).read_text())
    if cand["status"] != "CANDIDATE":
        raise StudyRefused("no candidate: the quasi-independent test is not run")
    if (root / res_rel).exists() or gitutil.history(root, str(res_rel)):
        raise StudyRefused("the quasi-independent test has already been run (one scoring only)")
    if not gitutil.tree_clean(root):
        raise StudyRefused("commit everything before the quasi-independent test")
    r = float(p["r_star"])
    ds, rows, X, folds, specs = load(root, p, target, "quasi_independent")
    c = S2.run_candidate(rows, X, folds, specs, cand["candidate"]["config"], root / OUT / "quasi")
    out = {
        "target": target,
        "limitation": "2024-01-02..2026-11-03: third use (T7 evaluation, S2 quasi-independent "
        "test); not independent evidence; T7 verdict unchanged",
        "candidate": wf.period_metrics(rows, c),
        "comparators": {},
    }
    if target == "A":
        out["comparators"]["t7_frozen_card"] = S2.frozen_card(root, ds, rows, X, folds)
    else:
        b = S2.run_candidate(rows, X, folds, specs, config(p, target), root / OUT / "quasi_base")
        out["comparators"]["baseline_refit"] = wf.period_metrics(rows, b)
        out["comparators"]["rule_vol"] = wf.period_metrics(rows, wf.run_rule_vol(rows, X, folds, r))
    cm = out["candidate"]
    out["adoption_recommended"] = all(
        cm["precision"] > v["precision"]
        and cm["false_alarms_per_year"] <= v["false_alarms_per_year"]
        for v in out["comparators"].values()
    )
    out["adoption_note"] = "personal reference only; the user decides"
    path = root / res_rel
    dump(path, out)
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("baseline", "select", "quasi"):
        s = sub.add_parser(name)
        s.add_argument("target", choices=["A", "B"])
    d = sub.add_parser("declare")
    d.add_argument("target", choices=["A", "B"])
    d.add_argument("n", type=int)
    d.add_argument("--groups", required=True)
    d.add_argument("--reason", required=True)
    a = sub.add_parser("attempt")
    a.add_argument("target", choices=["A", "B"])
    a.add_argument("n", type=int)
    args = ap.parse_args(argv)
    if args.cmd == "baseline":
        print(cmd_baseline(args.target))
    elif args.cmd == "declare":
        e = cmd_declare(args.target, args.n, args.groups.split(","), args.reason)
        print(json.dumps(e, indent=1))
    elif args.cmd == "attempt":
        print(json.dumps(cmd_attempt(args.target, args.n), indent=1, default=S2._jsonable))
    elif args.cmd == "select":
        print(cmd_select(args.target))
    else:
        print(cmd_quasi(args.target))
    return 0


if __name__ == "__main__":
    sys.exit(main())
