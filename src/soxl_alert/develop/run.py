"""S2 development driver (decision record 22; config/studies/S2.yaml development_plan).

  baselines                    selection-period naive / rule_vol / T7 reference and deff (M1)
  declare N --config F --reason TEXT
                               append the 'declared' line of attempt N (commit it before running)
  attempt N                    run attempt N on the selection period; append its 'result' line
  select                       choose the final candidate (writes experiments/S2/candidate.json)
  quasi                        the ONE quasi-independent scoring (needs the committed candidate)

All data come through ``StudyContext`` (firewall, access log). The quasi-independent outer years
are never computed by ``baselines`` or ``attempt``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from soxl_alert.config import PROJECT_ROOT, load_config
from soxl_alert.develop import attempts as AT
from soxl_alert.develop import wf
from soxl_alert.optimize import nested as N
from soxl_alert.optimize.calibration import SIMPLEST_FIRST
from soxl_alert.optimize.targets import Target
from soxl_alert.study import gitutil
from soxl_alert.study.config import load_study
from soxl_alert.study.context import StudyContext
from soxl_alert.study.errors import StudyRefused

ROOT = PROJECT_ROOT
OUT = Path("experiments/S2")
SPACE_FAMILIES = ("logreg", "random_forest", "lightgbm", "xgboost")
GROUPS = ("bands", "market", "price", "rsi", "stochastic", "volatility", "volume")


def plan(root=ROOT) -> dict:
    p = load_study(root, "S2").raw["development_plan"]
    sc = p["success_criteria"]
    if hashlib.sha256((root / sc["file"]).read_bytes()).hexdigest() != sc["sha256"]:
        raise StudyRefused("the FIXED success criteria file does not match its recorded SHA-256")
    return p


def dump(path: Path, obj) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(obj, indent=1, sort_keys=True, default=_jsonable) + "\n").encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _jsonable(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o).__name__)


def code_tree(root=ROOT) -> str:
    return gitutil.git(root, "rev-parse", "HEAD:src/soxl_alert").stdout.strip()


def load(root, p: dict, period: str):
    """(dataset, rows, X, folds) of 'selection' or 'quasi_independent' (outer years 2024-2026)."""
    role = p["roles"][period]
    cap = dt.date.fromisoformat(str(role["label_outcome_max"]))
    cfg = load_config()
    ctx = StudyContext(root, "S2")
    ds = ctx.development_dataset(cfg, cap)
    s, h, d = p["target"]
    rows = wf.study_rows(
        ds, Target("T7", s, int(h), d), cap, int(cfg["indicators"]["warmup_sessions"])
    )
    X = N.aligned(ds.features, rows)
    folds = N.nested_folds(rows, list(role["outer_years"]), int(p["inner_years"]))
    for of in folds:  # outer training never reaches the outer year
        if rows.t1.iloc[of.train].max() >= rows.index[of.test[0]]:
            raise AssertionError(f"outer {of.year}: training labels reach the outer year")
    return ds, rows, X, folds


def baseline_folds(root, rows, X, folds, r_star):
    spec = wf.card_spec(root, X.columns)
    t7 = wf.run_model(
        rows, X, folds, r_star, lambda of: (spec, N.inner_eval(spec, X, rows.y, of), {}), ["none"]
    )
    rv = wf.run_rule_vol(rows, X, folds, r_star)
    return t7, rv


# ----------------------------------------------------------------------------- commands
def cmd_baselines(root=ROOT) -> Path:
    p = plan(root)
    r = float(p["r_star"])
    ds, rows, X, folds = load(root, p, "selection")
    t7, rv = baseline_folds(root, rows, X, folds, r)
    years = None
    t7m, rvm = wf.period_metrics(rows, t7, years), wf.period_metrics(rows, rv, years)
    test, rv_alerts, groups = wf.pooled(rows, rv)
    y = rows.y[test]
    kmax = 20
    m1 = {
        "label": wf.deff(wf.acf(y, groups, kmax)),
        "rule_vol_alerts": wf.deff(wf.acf(rv_alerts.astype(float), groups, kmax)),
        "hits_along_rule_vol_alert_days": wf.deff(
            wf.acf(y[rv_alerts].astype(float), groups[rv_alerts], kmax)
        ),
        "acf_label": wf.acf(y, groups, kmax).tolist(),
        "acf_rule_vol_alerts": wf.acf(rv_alerts.astype(float), groups, kmax).tolist(),
        "note": "descriptive only (M1); thresholds are not changed",
    }
    out = {
        "period": "selection (outer years 2016-2023, label outcome <= 2023-12-29)",
        "rows_first": str(rows.index[folds[0].test[0]].date()),
        "rows_last": str(rows.index[folds[-1].test[-1]].date()),
        "naive": {
            "precision": t7m["base_rate"],
            "note": "base rate of the period (expected precision of random alerts)",
        },
        "rule_vol": rvm,
        "t7_reference": t7m,
        "t7_reference_folds": [f.info for f in t7],
        "thresholds": {
            "rule_vol": {f.year: f.threshold for f in rv},
            "t7_reference": {f.year: f.threshold for f in t7},
        },
        "deff_M1": m1,
    }
    path = root / OUT / "selection" / "baselines.json"
    dump(path, out)
    return path


def validate_config(cfgm: dict, p: dict) -> None:
    b = p["budget"]
    s, h, d = p["target"]
    bad = []
    if cfgm.get("label") != [s, int(h), d]:
        bad.append("label must be the T7 label")
    if (
        not set(cfgm["families"]) <= set(SPACE_FAMILIES)
        or len(cfgm["families"]) > b["families_max"]
    ):
        bad.append("families")
    if not set(cfgm["groups"]) <= set(GROUPS) or not cfgm["groups"]:
        bad.append("groups")
    if not set(cfgm["calibration_methods"]) <= set(SIMPLEST_FIRST):
        bad.append("calibration")
    if len(cfgm["calibration_methods"]) > b["calibration_max"]:
        bad.append("calibration count")
    if cfgm["trials"] > b["optuna"]["trials_max"] or cfgm["startup_trials"] != 10:
        bad.append("optuna")
    if cfgm["objective"] not in ("p5_lift", "inner_precision"):
        bad.append("objective")
    if float(cfgm["r_star"]) != float(p["r_star"]):
        bad.append("r_star")
    if bad:
        raise StudyRefused(f"attempt configuration outside the plan: {bad}")


def early_stop_state(root=ROOT) -> dict:
    st = AT.status(root)
    best, streak, stopped = None, 0, False
    for n, s in st.items():
        res = s["result"]
        if res is None:
            continue
        sel = res.get("summary") if res["status"] == "COMPLETE" else None
        if best is None and sel is not None:
            best, streak = (n, sel["precision"], sel["alert_days"]), 0
            continue
        if sel is not None and best is not None:
            margin = wf.improvement_margin(best[1], best[2])
            if sel["precision"] > best[1] + margin:
                best, streak = (n, sel["precision"], sel["alert_days"]), 0
                continue
        streak += 1
        if streak >= 3:
            stopped = True
    return {"best": best, "streak": streak, "stopped": stopped, "count": len(st)}


def cmd_declare(n: int, config_path: Path, reason: str, root=ROOT) -> dict:
    p = plan(root)
    cfgm = json.loads(Path(config_path).read_text(encoding="utf-8"))
    validate_config(cfgm, p)
    st = early_stop_state(root)
    if st["stopped"]:
        raise StudyRefused("early stop reached: no further attempts")
    if n > p["budget"]["max_attempts"]:
        raise StudyRefused("attempt budget (12) exhausted; more needs the user's approval")
    if n != st["count"] + 1:
        raise StudyRefused(f"next attempt number is {st['count'] + 1}")
    if not gitutil.tree_clean(root):
        raise StudyRefused("commit the code before declaring an attempt")
    return AT.append(
        root,
        {
            "n": n,
            "phase": "declared",
            "config": cfgm,
            "config_sha256": AT.sha(cfgm),
            "reason": reason,
            "code_commit": gitutil.git(root, "rev-parse", "HEAD").stdout.strip(),
            "code_tree": code_tree(root),
        },
    )


def run_candidate(rows, X, folds, specs, cfgm, out_dir: Path):
    def choose(of):
        return wf.search(
            X,
            rows.y,
            of,
            specs,
            cfgm,
            int(cfgm["seed"]) + of.year,
            out_dir / "trials" / f"outer_{of.year}.csv",
        )

    return wf.run_model(rows, X, folds, float(cfgm["r_star"]), choose, cfgm["calibration_methods"])


def cmd_attempt(n: int, root=ROOT) -> dict:
    p = plan(root)
    st = AT.status(root)
    if n not in st or st[n]["result"] is not None:
        raise StudyRefused(f"attempt {n} is not declared or already has a result")
    if not gitutil.committed_and_clean(root, AT.REL):
        raise StudyRefused("commit the declaration before running the attempt")
    dec = st[n]["declared"]
    if dec["code_tree"] != code_tree(root) or not gitutil.tree_clean(root):
        raise StudyRefused("code changed since the declaration; declare a new attempt")
    cfgm = dec["config"]
    out_dir = root / OUT / "attempts" / f"A{n:02d}"
    t0 = time.time()
    try:
        ds, rows, X, folds = load(root, p, "selection")
        base = json.loads((root / OUT / "selection" / "baselines.json").read_text())
        folds_out = run_candidate(rows, X, folds, ds.specs, cfgm, out_dir)
        sel = wf.period_metrics(rows, folds_out)
        crit = wf.judge(sel, base["rule_vol"], base["t7_reference"])
        result = {
            "attempt": n,
            "config_sha256": dec["config_sha256"],
            "selection": sel,
            "criteria": crit,
            "simplicity": wf.simplicity_key(folds_out),
            "folds": [f.to_json() for f in folds_out],
            "seconds": time.time() - t0,
        }
        sha = dump(out_dir / "result.json", result)
        summary = {
            k: sel[k]
            for k in ("precision", "alert_days", "hits", "alert_rate", "base_rate", "events")
        } | {"recall": sel["recall"], "verdict": crit["verdict"]}
        status, err = "COMPLETE", None
    except Exception as e:  # recorded, never retried silently
        sha, summary, status, err = None, None, "FAILED", f"{type(e).__name__}: {e}"
    entry = AT.append(
        root,
        {
            "n": n,
            "phase": "result",
            "status": status,
            "summary": summary,
            "result_sha256": sha,
            "error": err,
            "seconds": round(time.time() - t0, 1),
        },
    )
    entry["early_stop_after"] = early_stop_state(root)
    return entry


def cmd_select(root=ROOT) -> Path:
    st = AT.status(root)
    cands = []
    for n, s in st.items():
        res = s["result"]
        if res is None or res["status"] != "COMPLETE":
            continue
        r = json.loads((root / OUT / "attempts" / f"A{n:02d}" / "result.json").read_text())
        if (
            hashlib.sha256(
                (root / OUT / "attempts" / f"A{n:02d}" / "result.json").read_bytes()
            ).hexdigest()
            != res["result_sha256"]
        ):
            raise StudyRefused(f"attempt {n}: result file does not match the log")
        if r["criteria"]["verdict"] == "PASS":
            sel = r["selection"]
            cands.append(
                (-sel["precision"], sel["hits"], sel["alert_days"], tuple(r["simplicity"]), n)
            )
    out = {"rule": load_study(root, "S2").raw["development_plan"]["selection_rule"]}
    if not cands:
        out |= {"candidate": None, "status": "NO_CANDIDATE"}
    else:
        best_prec = min(c[0] for c in cands)
        tied = [c for c in cands if c[0] == best_prec]
        tied.sort(key=lambda c: (c[3], c[4]))
        n = tied[0][4]
        dec = st[n]["declared"]
        out |= {
            "status": "CANDIDATE",
            "candidate": {
                "attempt": n,
                "config": dec["config"],
                "config_sha256": dec["config_sha256"],
                "result_sha256": st[n]["result"]["result_sha256"],
            },
            "passing_attempts": [c[4] for c in cands],
        }
    path = root / OUT / "candidate.json"
    dump(path, out)
    return path


def cmd_quasi(root=ROOT) -> Path:
    p = plan(root)
    cand_rel = str(OUT / "candidate.json")
    res_rel = OUT / "quasi" / "result.json"
    if not gitutil.committed_and_clean(root, cand_rel):
        raise StudyRefused("the candidate-fix commit must come before the quasi-independent test")
    if (root / res_rel).exists() or gitutil.history(root, str(res_rel)):
        raise StudyRefused("the quasi-independent test has already been run (one scoring only)")
    if not gitutil.tree_clean(root):
        raise StudyRefused("commit everything before the quasi-independent test")
    cand = json.loads((root / cand_rel).read_text())
    r = float(p["r_star"])
    ds, rows, X, folds = load(root, p, "quasi_independent")
    t7, rv = baseline_folds(root, rows, X, folds, r)
    out = {
        "period": "quasi-independent (outer years 2024-2026, label outcome <= 2026-11-03)",
        "limitation": "T7's registered evaluation already used 2024-01-02..2026-10-29; this is "
        "not an independent evaluation; T7 verdict unchanged",
        "candidate_status": cand["status"],
        "rows_first": str(rows.index[folds[0].test[0]].date()),
        "rows_last": str(rows.index[folds[-1].test[-1]].date()),
        "rule_vol": wf.period_metrics(rows, rv),
        "t7_reference": wf.period_metrics(rows, t7),
        "t7_reference_folds": [f.info for f in t7],
        "t7_frozen_card": frozen_card(root, ds, rows, X, folds),
    }
    out["naive"] = {"precision": out["rule_vol"]["base_rate"]}
    if cand["status"] == "CANDIDATE":
        cfgm = cand["candidate"]["config"]
        fo = run_candidate(rows, X, folds, ds.specs, cfgm, root / OUT / "quasi")
        cm = wf.period_metrics(rows, fo)
        out["candidate"] = cm
        out["candidate_folds"] = [f.to_json() for f in fo]
        out["criteria"] = wf.judge(cm, out["rule_vol"], out["t7_reference"])
    path = root / res_rel
    dump(path, out)
    return path


def _pool(*ms: dict) -> dict:
    """Period metrics from summed counts (no lead time: its clusters are not stored)."""
    n = sum(m["rows"] for m in ms)
    ev = sum(m["events"] for m in ms)
    na = sum(m["alert_days"] for m in ms)
    tp = sum(m["hits"] for m in ms)
    return {
        "rows": n,
        "events": ev,
        "base_rate": ev / n,
        "alert_days": na,
        "alert_rate": na / n,
        "hits": tp,
        "precision": tp / na if na else float("nan"),
        "recall": tp / ev if ev else float("nan"),
        "miss_rate": 1 - tp / ev if ev else float("nan"),
        "false_alarms_per_year": (na - tp) * 252 / n,
    }


def cmd_summary(root=ROOT) -> Path:
    """Read-only: the three verdicts (selection, quasi-independent, 2016-2026) from committed
    result files. 2016-2026 pools the counts of the two periods (2023 rows whose label outcome
    falls in 2024 belong to neither)."""
    base = json.loads((root / OUT / "selection" / "baselines.json").read_text())
    cand = json.loads((root / OUT / "candidate.json").read_text())
    q = json.loads((root / OUT / "quasi" / "result.json").read_text())
    out = {"candidate": cand["candidate"], "periods": {}}
    sel = None
    if cand["status"] == "CANDIDATE":
        n = cand["candidate"]["attempt"]
        sel = json.loads((root / OUT / "attempts" / f"A{n:02d}" / "result.json").read_text())
    periods = {
        "selection_2016_2023": (
            sel["selection"] if sel else None,
            base["rule_vol"],
            base["t7_reference"],
        ),
        "quasi_independent_2024_2026": (q.get("candidate"), q["rule_vol"], q["t7_reference"]),
    }
    if sel:
        periods["all_2016_2026"] = (
            _pool(sel["selection"], q["candidate"]),
            _pool(base["rule_vol"], q["rule_vol"]),
            _pool(base["t7_reference"], q["t7_reference"]),
        )
    for name, (c, rv, t7) in periods.items():
        out["periods"][name] = {
            "candidate": c,
            "rule_vol": rv,
            "t7_reference": t7,
            "naive_precision": (c or rv)["base_rate"],
            "criteria": wf.judge(c, rv, t7) if c else None,
            "t7_reference_criteria": wf.judge(t7, rv, t7),
        }
    out["t7_frozen_card_2024_2026"] = q["t7_frozen_card"]
    path = root / OUT / "summary.json"
    dump(path, out)
    return path


def frozen_card(root, ds, rows, X, folds) -> dict:
    """T7 exactly as frozen: fit on the card's training rows, card threshold; report only."""
    card = json.loads((root / wf.CARD).read_text(encoding="utf-8"))
    tr = card["training"]
    spec = wf.card_spec(root, X.columns)
    idx = rows.index
    t1 = rows.t1.reindex(idx)
    m = (idx >= tr["first"]) & (idx <= tr["last"]) & (t1 <= tr["last_label_end"]).to_numpy()
    if int(m.sum()) != tr["rows"] or int(rows.y[m].sum()) != tr["events"]:
        return {"status": "NOT_REPRODUCED", "rows": int(m.sum()), "events": int(rows.y[m].sum())}
    model = spec.make().fit(X.loc[m], rows.y[m])
    test = np.concatenate([f.test for f in folds])
    groups = np.concatenate([np.full(len(f.test), f.year) for f in folds])
    s = model.predict_proba(X.iloc[test])
    a = s >= card["thresholds"]["model"]["warning"]
    lead = rows.lead.to_numpy(dtype=float)[test]
    return {"status": "OK", **wf.metrics(rows.y[test], a, lead, groups)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("baselines")
    d = sub.add_parser("declare")
    d.add_argument("n", type=int)
    d.add_argument("--config", required=True)
    d.add_argument("--reason", required=True)
    a = sub.add_parser("attempt")
    a.add_argument("n", type=int)
    sub.add_parser("select")
    sub.add_parser("quasi")
    sub.add_parser("status")
    sub.add_parser("summary")
    args = ap.parse_args(argv)
    if args.cmd == "baselines":
        print(cmd_baselines())
    elif args.cmd == "declare":
        print(json.dumps(cmd_declare(args.n, Path(args.config), args.reason), indent=1))
    elif args.cmd == "attempt":
        print(json.dumps(cmd_attempt(args.n), indent=1, default=_jsonable))
    elif args.cmd == "select":
        print(cmd_select())
    elif args.cmd == "quasi":
        print(cmd_quasi())
    elif args.cmd == "summary":
        print(cmd_summary())
    else:
        print(json.dumps(early_stop_state(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
