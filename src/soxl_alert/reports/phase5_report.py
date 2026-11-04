"""Phase 5 report, generated only from ``experiments/phase5/<run>/`` (never edited by hand)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def _f(x, nd=3, signed=False):
    if x is None or (isinstance(x, float) and x != x):
        return "n/a"
    return f"{x:+.{nd}f}" if signed else f"{x:.{nd}f}"


def _ci(d, nd=3):
    return f"{_f(d['lo'], nd)} .. {_f(d['hi'], nd)}"


def trial_summary(run_dir: Path) -> pd.DataFrame:
    rows = []
    for f in sorted((run_dir / "trials").glob("*.csv")):
        t = pd.read_csv(f)
        tid, year = f.stem.split("_")
        done = t[t["state"] == "COMPLETE"]
        r = {
            "target": tid,
            "year": int(year),
            "trials": len(t),
            "complete": len(done),
            "failed": int((t["state"] == "FAIL").sum()),
        }
        for fam in ("logreg", "random_forest", "lightgbm", "xgboost"):
            r[fam] = int((done.get("param_family") == fam).sum()) if len(done) else 0
        # Pareto (information): non-dominated on inner objective (max) and inner ECE (min)
        if len(done):
            v, e = done["value"].to_numpy(), done["inner_ece"].to_numpy()
            nd = [
                i
                for i in range(len(v))
                if not any(
                    v[j] >= v[i] and e[j] <= e[i] and (v[j] > v[i] or e[j] < e[i])
                    for j in range(len(v))
                )
            ]
            r["pareto"] = len(nd)
        errs = t.get("error")
        r["fail_reasons"] = (
            sorted({str(x).split(":")[0] for x in errs.dropna()}) if errs is not None else []
        )
        rows.append(r)
    return pd.DataFrame(rows)


def to_markdown(run_dir: Path) -> str:
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    s = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    p5 = meta["phase5_config"]
    ts = trial_summary(run_dir)
    o = [
        "# Phase 5 report: nested optimization and robust validation",
        "",
        f"Run `{meta['run_id']}` (commit `{meta['git_commit']}`, config sha256 "
        f"`{meta['config_sha256'][:16]}…`, Optuna {meta['optuna_version']}). Generated from "
        f"`experiments/phase5/{meta['run_id']}/`; do not edit by hand. Plan: "
        "`docs/phase5_plan.md`.",
        "",
        "**Development period only.** The final OOS period (from "
        f"{meta['final_oos_start']}) was not read. Outer years "
        f"{p5['outer_years'][0]}-{p5['outer_years'][-1]} were already seen by the Phase 4 agents "
        "(Phase 3 pooled 2014-2023 results), so these figures test robustness inside the "
        "development period; they are not independent evidence. Agent proposals are treated as "
        "pre-registered hypotheses, not discoveries.",
        "",
        "## Search budget",
        "",
        f"{len(ts)} studies, {int(ts['trials'].sum()) if len(ts) else 0} trials "
        f"({int(ts['complete'].sum()) if len(ts) else 0} complete, "
        f"{int(ts['failed'].sum()) if len(ts) else 0} failed and kept in the logs). "
        f"Budget per study: {p5['optuna']['trials']} trials, timeout {p5['optuna']['timeout_s']} s.",
        "",
    ]
    if len(ts):
        agg = ts.groupby("target")[
            [
                "trials",
                "complete",
                "failed",
                "logreg",
                "random_forest",
                "lightgbm",
                "xgboost",
                "pareto",
            ]
        ].sum()
        o += [
            "| target | trials | complete | failed | logreg | RF | LightGBM | XGBoost | "
            "Pareto points (objective vs ECE) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for tid, r in agg.iterrows():
            o.append(
                f"| {tid} | {r['trials']} | {r['complete']} | {r['failed']} | {r['logreg']} | "
                f"{r['random_forest']} | {r['lightgbm']} | {r['xgboost']} | {r['pareto']} |"
            )
        o.append("")
    o += [
        "## Verdicts",
        "",
        "Grades follow `docs/phase5_plan.md` section 10. Core = test vs reference survives Holm, "
        "PR-AUC above naive (CI), ECE, Brier skill (CI), label permutation.",
        "",
        "| result | target | grade | core checks | years > naive | regimes ok | events ok | "
        "VIX dependent | direction | feature-selection claim | beats Phase 3 best (CI) |",
        "|---|---|---|---|---:|---|---|---|---|---|---|",
    ]
    for name, gr in s["grades"].items():
        sc = s["scores"][name]
        core = ", ".join(
            f"{k}={'ok' if v else 'fail'}" for k, v in gr["checks"].items() if k != "years_better"
        )
        o.append(
            f"| `{name}` | {sc['key']} | **{gr['grade']}** | {core} | {gr['years_better']}/"
            f"{len(sc['by_year'])} | {gr['regime_ok']} | {gr['sample_ok']} | {gr['vix_dependent']} "
            f"| {gr['directional']} | {gr['feature_selection_claim']} | "
            f"{gr['improves_on_phase3_best']} |"
        )
    o += [
        "",
        "## Multiple comparisons (Holm family fixed before the run)",
        "",
        f"{len(s['tests'])} tests; one-sided block-bootstrap P(Δ PR-AUC ≤ 0), "
        f"{p5['bootstrap_reps']} replicates (block {p5['bootstrap_block']}), so the smallest "
        f"reportable p is {1 / p5['bootstrap_reps']:.4f}. α = {p5['alpha']}.",
        "",
        "| test | p | Holm | BH | pass |",
        "|---|---:|---:|---:|---|",
    ]
    for t in s["tests"]:
        o.append(
            f"| {t['test']} | {_f(t['p'], 4)} | {_f(t['holm'], 4)} | {_f(t['bh'], 4)} | "
            f"{'**yes**' if t['pass'] else 'no'} |"
        )
    o += [
        "",
        "## Direction tests",
        "",
        "D1: PR-AUC on the directional label of the directional score minus the "
        "non-directional (any) score. D2: AUC of the directional score for 'this side' among "
        "rows where exactly one side was touched (0.5 = no direction information).",
        "",
        "| test | rows | PR-AUC directional | PR-AUC any-score | Δ 90% CI | p | one-sided events | "
        "share this side | D2 AUC | D2 90% CI |",
        "|---|---:|---:|---:|---|---:|---:|---:|---:|---|",
    ]
    dirs = {
        **{k: v for k, v in s["directions"].items() if v},
        **{f"{k} (agent)": v for k, v in s.get("agent_directions", {}).items()},
    }
    for k, d in dirs.items():
        o.append(
            f"| {k} | {d['n']} | {_f(d['pr_auc_directional'])} | {_f(d['pr_auc_any_score'])} "
            f"| {_f(d['diff_ci90'][0], signed=True)} .. {_f(d['diff_ci90'][1], signed=True)} | "
            f"{_f(d['p_le_0'], 4)} | {d['n_one_sided_events']} | {_f(d['share_directional'])} | "
            f"{_f(d['direction_auc'])} | {_f(d['direction_auc_ci90'][0])} .. "
            f"{_f(d['direction_auc_ci90'][1])} |"
        )
    o += [
        "",
        "## Sample size",
        "",
        f"Rule: at least {p5['gates']['min_events_total']} outer events in total and "
        f"{p5['gates']['min_events_per_year']} in every outer year; otherwise conclusions are "
        "limited whatever the performance.",
        "",
        "| result | events | " + " | ".join(str(y) for y in p5["outer_years"]) + " |",
        "|---|---:|" + "---:|" * len(p5["outer_years"]),
    ]
    for name, sc in s["scores"].items():
        o.append(
            f"| `{name}` | {sc['events']} | "
            + " | ".join(
                str(sc["by_year"].get(str(y), {}).get("events", "")) for y in p5["outer_years"]
            )
            + " |"
        )
    o += ["", "## Results in detail", ""]
    for name, sc in s["scores"].items():
        o += _detail(name, sc, s["controls"].get(name, {}), p5)
    return "\n".join(o)


def _detail(name, sc, ctrl, p5) -> list[str]:
    m, b = sc["metrics"], sc["bootstrap"]
    o = [
        f"### `{name}` — {sc['key']}",
        "",
        f"Outer rows {sc['n_test']} ({sc['test_period'][0]} .. {sc['test_period'][1]}), "
        f"events {sc['events']}, prevalence {_f(sc['prevalence'])}.",
        "",
        "| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for k, v in m.items():
        ci = b["pr_auc"].get(k)
        o.append(
            f"| {k} | {_f(v['pr_auc'])} | {_ci(ci) if ci else ''} | {_f(v['roc_auc'])} | "
            f"{_f(v['brier_skill_vs_naive'], signed=True)} | {_f(v['ece'])} | "
            f"{_f(v['slope'], 2)} | {_f(v['intercept'], 2)} |"
        )
    bss = b["brier_skill"].get("model")
    o += [
        "",
        "Differences (model = calibrated output): "
        + "; ".join(f"{k}: {_ci(v)} (p {_f(v['p_le_0'], 4)})" for k, v in b["diff"].items())
        + (f". Brier skill 90% CI {_ci(bss)}." if bss else "."),
        "",
    ]
    o += [
        "Calibration methods on the same outer predictions (information; the procedure used "
        "the inner choice):",
        "",
        "| method | Brier skill | ECE | slope |",
        "|---|---:|---:|---:|",
    ]
    for k, v in sc["calibration_methods"].items():
        o.append(
            f"| {k} | {_f(v['brier_skill_vs_naive'], signed=True)} | {_f(v['ece'])} | "
            f"{_f(v['slope'], 2)} |"
        )
    a = sc["alerts"]
    o += [
        "",
        f"Alerts: {a['n_alerts']} ({_f(a['alert_rate'])} of rows), precision "
        f"{_f(a['precision'])}, recall {_f(a['recall'])}, F1 {_f(a['f1'])}, "
        f"TP {a['tp']} / FP {a['fp']} / FN {a['fn']} / TN {a['tn']}, mean lead "
        f"{_f(a['lead_time_mean'], 2)} sessions, median max up / down after an alert "
        f"{_f(a['after_alert_max_up_median'])} / {_f(a['after_alert_max_down_median'])}.",
        "",
        "| year | rows | events | prevalence | PR-AUC | lift | rule_vol | "
        f"{sc['fixed_best']} | chosen | calib. | k |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|",
    ]
    chosen = {c["year"]: c for c in sc["chosen"]}
    for y, v in sc["by_year"].items():
        c = chosen.get(int(y), {})
        o.append(
            f"| {y} | {v['n']} | {v['events']} | {_f(v['prevalence'])} | {_f(v['pr_auc'])} | "
            f"{_f(v['lift'], 2)} | {_f(v.get('pr_auc_rule_vol'))} | "
            f"{_f(v.get('pr_auc_' + sc['fixed_best']))} | {c.get('family', '')} "
            f"({c.get('n_features', '')} f.) | {c.get('calibration', '')} | {c.get('k', '')} |"
        )
    o += [
        "",
        "| regime | rows | events | prevalence | PR-AUC | lift |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for grp in sc["regimes"].values():
        for g, v in grp.items():
            flag = "" if v["events"] >= p5["gates"]["min_regime_events"] else " (too few events)"
            o.append(
                f"| {g}{flag} | {v['n']} | {v['events']} | {_f(v['prevalence'])} | "
                f"{_f(v['model'])} | {_f(v['lift'], 2)} |"
            )
    o.append("")
    pm = ctrl.get("permutation")
    if pm:
        o.append(
            f"- Label permutation ({len(pm['permuted'])} circular shifts, chosen specs fixed — "
            f"selection not repeated, so not conservative): real raw PR-AUC {_f(pm['real'])}, "
            f"permuted mean {_f(pm['permuted_mean'])}, 95th pct {_f(pm['permuted_q95'])}, "
            f"p = {_f(pm['p'], 4)}."
        )
    rs = ctrl.get("random_subsets")
    if rs and rs.get("applicable"):
        o.append(
            f"- Random feature subsets of the same size ({len(rs['random'])}): real "
            f"{_f(rs['real'])}, random 90th pct {_f(rs['random_q90'])}, share at or above "
            f"real {_f(rs['share_at_or_above'], 2)}."
        )
    vx = ctrl.get("vix")
    if vx and vx.get("applicable"):
        o.append(
            f"- VIX: PR-AUC as is {_f(vx['pr_auc']['asis'])}, lagged one session "
            f"{_f(vx['pr_auc']['lagged'])} (Δ CI {_ci(vx['lagged_minus_asis_ci90'])}), "
            f"removed {_f(vx['pr_auc']['removed'])} (Δ CI "
            f"{_ci(vx['removed_minus_asis_ci90'])}); share of lift above 1 lost without VIX "
            f"{_f(vx['lift_loss_share_removed'], 2)}."
        )
    elif vx:
        o.append("- VIX: not used by this result.")
    o.append("")
    return o


def write(run_dir: Path, reports_dir: Path) -> Path:
    path = reports_dir / "phase5_report.md"
    path.write_text(to_markdown(run_dir) + "\n", encoding="utf-8")
    return path


def log_experiment(run_dir: Path, root: Path) -> Path:
    """Append (once) the run to ``experiments/experiment_log.csv``."""
    import csv
    from collections import Counter

    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    s = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    log = root / "experiments" / "experiment_log.csv"
    with log.open(encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if any(r and r[0] == meta["run_id"] for r in rows):
        return log
    grades = Counter(g["grade"] for g in s["grades"].values())
    core = sum(
        all(v for k, v in g["checks"].items() if k != "years_better") for g in s["grades"].values()
    )
    with log.open("a", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerow(
            [
                meta["run_id"],
                meta["created_utc"],
                5,
                "nested Optuna walk-forward (outer 2016-2023) + Phase 4 candidates + 8 controls",
                meta["git_commit"],
                meta["config_sha256"],
                meta["data_sha256"]["features"],
                meta["data_sha256"]["labels_dev"],
                len(s["grades"]),
                json.dumps(dict(grades), ensure_ascii=False),
                json.dumps({"core_checks_passed": core}),
                str((run_dir / "summary.json").relative_to(root)),
            ]
        )
    return log
