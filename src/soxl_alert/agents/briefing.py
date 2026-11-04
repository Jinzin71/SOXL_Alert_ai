"""The briefing every agent receives: development-period evidence only.

Built from the committed Phase 2 / Phase 3 reports and the feature registry. It contains nothing
from the final OOS period (those labels are never computed outside the final evaluation).
"""

from __future__ import annotations

import json
from pathlib import Path

MODELS = (
    "naive",
    "rule_chart",
    "rule_vol",
    "logreg_chart",
    "logreg_all",
    "random_forest",
    "lightgbm",
    "xgboost",
)


def build_briefing(root: Path, specs) -> str:
    p2 = json.loads((root / "reports" / "phase2_report.json").read_text(encoding="utf-8"))
    p3 = json.loads((root / "reports" / "phase3_baselines.json").read_text(encoding="utf-8"))
    per = p2["periods"]
    o = [
        "## Goal",
        "Early warning of SOXL surges and crashes after each US close: probabilities of an up "
        "event and a down event within 1, 3 or 5 sessions. Research only; no trading.",
        "",
        "## Data and periods",
        f"- Daily SOXL OHLCV (adjusted) plus SOXX, QQQ, SPY, VIX, {per['series'][0]}..; "
        f"development period {per['development'][0]}..{per['development'][1]} "
        f"({per['development_rows']} rows); final OOS from {per['final_oos_start']} is sealed.",
        "- Chart indicators follow the user's Meritz MTS settings: E-band = SMA20 x (1 +/- 15%), "
        "RSI(14) Cutler, Signal EMA9, Stochastic %K EMA5 of fast %K(12), %D EMA5, MA5/MA20.",
        "",
        "## Labels (reference price = close of t)",
        "- close_fixed: C[t+h]/C[t]-1 beyond +/-5%, +/-8%, +/-12% for h=1,3,5 (at horizon close).",
        "- barrier_fixed: same thresholds touched by High/Low at any time in t+1..t+h.",
        "- close_vol / barrier_vol: threshold 2.0 x sigma20 x sqrt(h) (sigma20 = 20-day log-return "
        "std known at t); median thresholds 8.6% / 14.8% / 19.2%.",
        "- Labels overlap h days, so the effective sample is about n/h.",
        "",
        "## Phase 3 walk-forward results (one fold per test year 2014-2023, train on all earlier "
        "development rows, purged; hyperparameters fixed in advance; pooled test rows)",
        "",
        "PR-AUC per model; prevalence = event rate in the test rows; * = beats naive with the "
        "90% block-bootstrap interval above 0.",
        "",
        "| target | events/n | prevalence | " + " | ".join(MODELS) + " |",
        "|---|---|---|" + "---|" * len(MODELS),
    ]
    res = p3["results"]
    for key, r in res.items():
        cells = []
        for m in MODELS:
            x = r["models"][m]
            star = "*" if m != "naive" and x["pr_auc_ci90"].get("diff_lo", -1) > 0 else ""
            cells.append(f"{x['pr_auc']:.3f}{star}")
        o.append(
            f"| {key} | {r['test_events']}/{r['n_test']} | {r['test_prevalence']:.3f} | "
            + " | ".join(cells)
            + " |"
        )
    o += ["", "Brier skill vs naive (negative = worse calibrated than the base rate) and ECE:", ""]
    o += [
        "| target | " + " | ".join(f"{m} BSS/ECE" for m in MODELS[1:]) + " |",
        "|---|" + "---|" * (len(MODELS) - 1),
    ]
    for key, r in res.items():
        o.append(
            f"| {key} | "
            + " | ".join(
                f"{r['models'][m]['brier_skill_vs_naive']:+.3f}/{r['models'][m]['ece']:.3f}"
                for m in MODELS[1:]
            )
            + " |"
        )
    o += [
        "",
        "PR-AUC by test year (best non-naive model per target, as lift = PR-AUC / prevalence):",
        "",
    ]
    years = [str(y) for y in p3["meta"]["test_years"]]
    o += ["| target | model | " + " | ".join(years) + " |", "|---|---|" + "---|" * len(years)]
    for key, r in res.items():
        best = max((m for m in MODELS if m != "naive"), key=lambda m: r["models"][m]["pr_auc"])
        cells = []
        for y in years:
            b = r["by_year"][y]
            v = b[best] / b["prevalence"] if b["prevalence"] > 0 and b[best] == b[best] else None
            cells.append("" if v is None else f"{v:.1f}")
        o.append(f"| {key} | {best} | " + " | ".join(cells) + " |")
    o += [
        "",
        "Regimes (known at t; vol = tercile of rv_20's 252-day rank, trend = close vs "
        "SMA200): PR-AUC of rule_vol / logreg_all / lightgbm, with prevalence:",
        "",
    ]
    regs = ["low_vol", "mid_vol", "high_vol", "uptrend", "downtrend"]
    o += ["| target | " + " | ".join(regs) + " |", "|---|" + "---|" * len(regs)]
    for key, r in res.items():
        o.append(
            f"| {key} | "
            + " | ".join(
                f"{r['by_regime'][g]['prevalence']:.2f}: {r['by_regime'][g]['rule_vol']:.3f}/"
                f"{r['by_regime'][g]['logreg_all']:.3f}/{r['by_regime'][g]['lightgbm']:.3f}"
                if g in r["by_regime"]
                else ""
                for g in regs
            )
            + " |"
        )
    o += [
        "",
        "Most influential features (logreg_all standardized coefficients; LightGBM gain "
        "share), mean over folds:",
        "",
    ]
    for key, r in res.items():
        lr = ", ".join(
            f"{k} {v:+.2f}" for k, v in list(r["logreg_all_top_coefficients"].items())[:5]
        )
        lg = ", ".join(
            f"{k} {v:.3f}"
            for k, v in list(r["tree_top_importances"].get("lightgbm", {}).items())[:5]
        )
        o.append(f"- {key}: logreg [{lr}]; lightgbm [{lg}]")
    o += [
        "",
        "## Known limitations",
        "- Rare-event (vol) labels have 77-181 events per direction over 10 test years.",
        "- logreg_all is over-confident (top decile predicted >> observed); correlated features "
        "carry opposite-sign coefficients.",
        "- Lift is smaller in 2022-2023 than earlier.",
        "- Semiconductor breadth features are disabled (survivorship bias in the constituent data).",
        "",
        "## Feature list (name - group - description)",
        "",
    ]
    o += [f"- `{s.name}` - {s.group} - {s.description}" for s in specs]
    return "\n".join(o) + "\n"
