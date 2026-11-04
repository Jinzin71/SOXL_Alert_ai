"""Phase 6-2..6-4 report, generated only from ``experiments/phase6/<run>/``."""

from __future__ import annotations

import json
from pathlib import Path


def _f(x, nd=3):
    if x is None or (isinstance(x, float) and x != x):
        return "n/a"
    if isinstance(x, float) and x == float("inf"):
        return "inf"
    return f"{x:.{nd}f}"


def to_markdown(run_dir: Path) -> str:
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    s = json.loads((run_dir / "rate_study.json").read_text(encoding="utf-8"))
    inv_path = run_dir / "oos_invariance.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8")) if inv_path.exists() else None
    o = [
        "# Phase 6-2..6-4: alert rates, T8 gate, T7 recent years",
        "",
        f"Run `{meta['run_id']}` (commit `{meta['git_commit']}`, config sha256 "
        f"`{meta['config_sha256'][:16]}…`). Generated from `experiments/phase6/{meta['run_id']}/`; "
        "do not edit by hand. Plan: `docs/phase6_plan.md`.",
        "",
        "**Development period only** (outer years 2016-2023 of Phase 5 run "
        f"`{s['inputs']['phase5_run']}`). These years were used for model selection in Phases 3-5, "
        "so nothing here is independent evidence. The final OOS period was not read "
        f"(oos_evaluated = {meta['oos_evaluated']}).",
        "",
        "Intervals: 90 % moving-block bootstrap (block 20, 2,000 replicates, same rows for every "
        "model and rate). They are **unadjusted** for the choice among 3 rates and 2 candidates; "
        "`Bonf. lo` is the Bonferroni (m = 6) lower bound, shown as a sensitivity. Intervals "
        "reported for the selected rate are post-selection, exploratory intervals.",
        "",
    ]
    if inv:
        p = inv["pipeline"]
        o += [
            "## OOS isolation",
            "",
            f"- Study re-run with random values in every final-OOS row: identical output = "
            f"**{inv['study_identical']}** (sha256 `{inv['study_sha256'][:16]}…`).",
            f"- Features and labels rebuilt from sources with random OOS prices: development "
            f"rows identical = features **{p['features_equal']}**, labels **{p['labels_equal']}** "
            f"({p['dev_rows']} rows).",
            "",
        ]
    for tid, t in s["targets"].items():
        a = t["audit"]
        o += [
            f"## {tid} — {t['key']} (horizon {t['horizon']} sessions)",
            "",
            f"Phase 5 outer scores reproduced (max abs diff {t['max_reproduction_diff']:.1e}); "
            f"reference before every outer year: {a['reference_before_outer_year']}; inner folds "
            f"separated: {a['inner_folds_separated']}; vol-rank ABSTAIN days: "
            f"{t['abstain_days_volrank']}.",
            "",
            "### Day-level (selection uses these only)",
            "",
            "| rate | score | days | events | base | alert rate | alert days | precision | "
            "90% CI | Bonf. lo | recall | F1 | lead | HIGH ALERT prec. | WARNING prec. | "
            "WATCH prec. |",
            "|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        b = t["bootstrap"]
        for r, x in t["rates"].items():
            for which in ("model", "volrank"):
                d = x[which]["day"]
                ci = b["precision"][f"{which}@{r}"]
                tr = d["tiers"]
                o.append(
                    f"| {r} | {which} | {d['days']} | {d['events']} | {_f(d['base_rate'])} | "
                    f"{_f(d['alert_rate'])} | {d['alert_days']} | {_f(d['precision'])} | "
                    f"{_f(ci['lo'])} .. {_f(ci['hi'])} | {_f(ci['lo_bonferroni'])} | "
                    f"{_f(d['recall'])} | {_f(d['f1'])} | {_f(d['lead_mean'], 2)} | "
                    f"{_f(tr['HIGH ALERT']['precision'])} ({tr['HIGH ALERT']['days']}) | "
                    f"{_f(tr['WARNING']['precision'])} ({tr['WARNING']['days']}) | "
                    f"{_f(tr['WATCH']['precision'])} ({tr['WATCH']['days']}) |"
                )
        o += [
            "",
            "Paired precision difference, model − vol-rank (same days, same replicates):",
            "",
            "| rate | 90% CI | Bonf. lo |",
            "|---|---|---:|",
        ]
        for k, v in b["diff"].items():
            o.append(f"| {k} | {_f(v['lo'])} .. {_f(v['hi'])} | {_f(v['lo_bonferroni'])} |")
        o += [
            "",
            "### By year (day-level precision / base rate, alert days)",
            "",
            "| rate | score | "
            + " | ".join(next(iter(t["rates"].values()))["model"]["by_year"])
            + " |",
            "|---|---|" + "---|" * len(next(iter(t["rates"].values()))["model"]["by_year"]),
        ]
        for r, x in t["rates"].items():
            for which in ("model", "volrank"):
                cells = [
                    f"{_f(v['precision'], 2)} / {_f(v['base_rate'], 2)} ({v['alert_days']})"
                    for v in x[which]["by_year"].values()
                ]
                o.append(f"| {r} | {which} | " + " | ".join(cells) + " |")
        o += [
            "",
            "### By regime (day-level precision / base rate, events)",
            "",
            "| rate | score | regime | days | events | base | alert days | precision | recall |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
        for r, x in t["rates"].items():
            for which in ("model", "volrank"):
                for grp in ("by_vol", "by_trend"):
                    for g, v in x[which][grp].items():
                        o.append(
                            f"| {r} | {which} | {g} | {v['days']} | {v['events']} | "
                            f"{_f(v['base_rate'])} | {v['alert_days']} | "
                            f"{_f(v['precision'])} | {_f(v['recall'])} |"
                        )
        o += [
            "",
            "### Episode-level (descriptive, no intervals; not mixed with day-level)",
            "",
            "| rate | score | episodes | mean / max length | precision (dedup) | precision incl. "
            "duplicates | duplicate episodes | clusters | cluster recall | clusters hit "
            "repeatedly |",
            "|---|---|---:|---|---:|---:|---:|---:|---:|---:|",
        ]
        for r, x in t["rates"].items():
            for which in ("model", "volrank"):
                e = x[which]["episodes"]
                o.append(
                    f"| {r} | {which} | {e['episodes']} | {_f(e['episode_len_mean'], 2)} / "
                    f"{e['episode_len_max']} | {_f(e['episode_precision'])} | "
                    f"{_f(e['episode_precision_incl_duplicates'])} | {e['duplicate_episodes']} | "
                    f"{e['clusters']} | {_f(e['cluster_recall'])} | "
                    f"{e['clusters_hit_by_several_episodes']} |"
                )
        o.append("")
    sel = s["rate_selection"]
    o += [
        "## Rate selection (rule fixed in config `phase6.rate_rule`, T7, day-level)",
        "",
        "| rate | precision / base | lift ≥ 2 | CI lo > base | years above base | ≥ 6 years | "
        "regimes ok | pass | pass with Bonferroni lower bound |",
        "|---|---:|---|---|---:|---|---|---|---|",
    ]
    for r, c in sel["primary"]["per_rate"].items():
        cb = sel["bonferroni"]["per_rate"][r]
        o.append(
            f"| {r} | {_f(c['precision_lift'], 2)} | {c['lift_ok']} | {c['ci_ok']} | "
            f"{c['years_above']}/8 | {c['years_ok']} | {c['regimes_ok']} | **{c['pass']}** | "
            f"{cb['pass']} |"
        )
    o += [
        "",
        f"Rule result r* = **{sel['primary']['r_star']}** (with Bonferroni lower bounds: "
        f"{sel['bonferroni']['r_star']}).",
        "",
    ]
    g = s["t8_gate"]
    o += ["## T8 gate at r*", ""]
    if g.get("primary"):
        for name in ("primary", "bonferroni"):
            c = g[name]
            o.append(
                f"- {name}: Phase 5 grade ok {c['grade_ok']}, precision/base "
                f"{_f(c['precision_lift'], 2)} (≥1.5: {c['lift_ok']}), CI lo > base {c['ci_ok']}, "
                f"years above base {c['years_above']}/8 ({c['years_ok']}), beats vol-rank "
                f"(paired) {c['beats_volrank']} → include **{c['include']}**"
            )
    else:
        o.append("- no r*: gate not evaluated")
    rec = s["recent"]
    o += [
        "",
        "## T7 recent years (descriptive; no model change)",
        "",
        "| year | days | events | base | lift T7 | lift rule_vol | lift logreg_all | ECE T7 | "
        "calib. slope | high-vol share | downtrend share |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for y, v in rec["years"].items():
        o.append(
            f"| {y} | {v['days']} | {v['events']} | {_f(v['base_rate'])} | "
            f"{_f(v['lift_model'], 2)} | {_f(v.get('lift_rule_vol'), 2)} | "
            f"{_f(v.get('lift_logreg_all'), 2)} | {_f(v['ece_model'])} | "
            f"{_f(v['calibration_slope'], 2)} | {_f(v['vol_mix'].get('high_vol', 0.0), 2)} | "
            f"{_f(v['trend_mix'].get('downtrend', 0.0), 2)} |"
        )
    o += [
        "",
        "Feature drift (mean |median training percentile − 0.5| of the outer year's rows):",
        "",
    ]
    for y, v in rec["feature_drift"].items():
        top = ", ".join(f"{k} {x}" for k, x in v["top"].items())
        o.append(f"- {y}: {_f(v['mean_abs_median_shift'])}; largest: {top}")
    o += ["", "Rolling 252-session PR-AUC lift (every 21 sessions; end date: T7 / rule_vol):", ""]
    o.append(
        ", ".join(
            f"{r['end']}: {_f(r['lift_model'], 2)}/{_f(r['lift_rule_vol'], 2)}"
            for r in rec["rolling_252"]
        )
    )
    if rec["regimes_at_r_star_2022_2023"]:
        o += ["", "2022-2023 by regime at r* (days, events, alert days, precision):", ""]
        for k, v in rec["regimes_at_r_star_2022_2023"].items():
            o.append(
                f"- {k}: "
                + "; ".join(
                    f"{g} {x['days']}/{x['events']}/{x['alert_days']}/{_f(x['precision'], 2)}"
                    for g, x in v.items()
                )
            )
    return "\n".join(o) + "\n"


def write(run_dir: Path, reports_dir: Path) -> Path:
    path = reports_dir / "phase6_rate_study.md"
    path.write_text(to_markdown(run_dir), encoding="utf-8")
    return path
