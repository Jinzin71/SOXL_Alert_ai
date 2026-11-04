"""Python adjudication of shortlisted agent candidates (plan section 5, round 5).

Each candidate is re-evaluated with exactly the Phase 3 protocol -- development rows only, one fold
per test year 2014-2023, purged, refitted per fold -- next to the baselines it names, and its own
acceptance criterion is checked mechanically. Agent opinion plays no part here.
"""

from __future__ import annotations

import numpy as np

from soxl_alert.models.baselines import (
    CHART_GROUPS,
    DEFAULT_TREE_PARAMS,
    LogReg,
    NaivePrevalence,
    TreeModel,
    VolRule,
    make_models,
)
from soxl_alert.validation import metrics as M
from soxl_alert.validation.evaluate import evaluate_target

CANDIDATE = "candidate"


def candidate_model(p: dict, tree_params: dict | None = None):
    fam = p["model_family"]
    cols = () if p["features"] == "all" else tuple(p["features"])
    params = dict(p.get("parameters") or {})
    if fam == "rule_vol":
        return VolRule(name=CANDIDATE)
    if fam == "logreg":
        return LogReg(name=CANDIDATE, columns=cols, C=float(params.get("C", 1.0)))
    base = {**DEFAULT_TREE_PARAMS[fam], **((tree_params or {}).get(fam, {})), **params}
    return TreeModel(name=CANDIDATE, kind=fam, params=base, columns=cols)


def best_phase3(phase3_results: dict, key: str) -> str:
    models = phase3_results[key]["models"]
    return max((m for m in models if m != "naive"), key=lambda m: models[m]["pr_auc"])


def adjudicate_one(ds, cfg: dict, phase3_results: dict, p: dict) -> dict:
    t = p["target"]
    key = f"{t['scenario']}__h{t['horizon']}__{t['direction']}"
    best = best_phase3(phase3_results, key)
    chart_cols = [s.name for s in ds.specs if s.group in CHART_GROUPS]
    ladder = {m.name: m for m in make_models(chart_cols, cfg["logreg_C"], cfg.get("tree_params"))}

    def models():
        fresh = {
            m.name: m for m in make_models(chart_cols, cfg["logreg_C"], cfg.get("tree_params"))
        }
        chosen = [NaivePrevalence(), fresh["rule_vol"], fresh["logreg_all"]]
        if best not in ("rule_vol", "logreg_all"):
            chosen.append(fresh[best])
        chosen.append(candidate_model(p, cfg.get("tree_params")))
        return chosen

    assert best in ladder
    r = evaluate_target(
        ds, t["scenario"], t["horizon"], t["direction"], cfg, models, keep_predictions=True
    )
    ac = p["acceptance_criterion"]
    base_name = best if ac["baseline"] == "best_phase3" else ac["baseline"]
    y, pred, dates = r.pop("_y"), r.pop("_pred"), r.pop("_dates")
    cand = r["models"][CANDIDATE]
    delta = cand["pr_auc"] - r["models"][base_name]["pr_auc"]
    ci = M.block_bootstrap_ci(
        y,
        {base_name: pred[base_name], CANDIDATE: pred[CANDIDATE]},
        M.pr_auc,
        cfg["bootstrap_reps"],
        cfg["bootstrap_block"],
        cfg["seed"],
        baseline=base_name,
    )[CANDIDATE]
    years_better = sum(
        1
        for b in r["by_year"].values()
        if b[CANDIDATE] == b[CANDIDATE] and b[CANDIDATE] > b[base_name]
    )
    checks = {
        "min_delta": bool(delta >= ac["min_delta"]),
        "ci_above_zero": bool(ci["diff_lo"] > 0) if ac["require_ci_above_zero"] else None,
        "max_ece": bool(cand["ece"] <= ac["max_ece"]) if ac.get("max_ece") is not None else None,
        "min_years_better": (
            bool(years_better >= ac["min_years_better"])
            if ac.get("min_years_better") is not None
            else None
        ),
    }
    passed = all(v for v in checks.values() if v is not None)
    return {
        "id": p["id"],
        "role": p["role"],
        "target": key,
        "model_family": p["model_family"],
        "n_features": len(ds.specs) if p["features"] == "all" else len(p["features"]),
        "baseline": base_name,
        "best_phase3": best,
        "candidate": {k: cand[k] for k in ("pr_auc", "roc_auc", "brier_skill_vs_naive", "ece")},
        "baseline_pr_auc": r["models"][base_name]["pr_auc"],
        "best_phase3_pr_auc": r["models"][best]["pr_auc"],
        "rule_vol_pr_auc": r["models"]["rule_vol"]["pr_auc"],
        "prevalence": r["test_prevalence"],
        "delta": float(delta),
        "delta_ci90": [ci["diff_lo"], ci["diff_hi"]],
        "p_delta_le_0": ci["p_diff_le_0"],
        "years_better": years_better,
        "alerts": cand["alerts"],
        "checks": checks,
        "passed": bool(passed),
        "acceptance_criterion": ac,
        "n_test": r["n_test"],
        "test_events": r["test_events"],
        "test_rows_end": str(np.max(dates).date()),
    }


def adjudicate(ds, cfg: dict, phase3_results: dict, candidates: list[dict]) -> dict:
    results = [adjudicate_one(ds, cfg, phase3_results, p) for p in candidates]
    return {
        "n_candidates": len(results),
        "n_passed": sum(r["passed"] for r in results),
        "multiple_testing_note": (
            f"{len(results)} candidates were tested on the same development folds; with this many "
            "tries some pass by chance. Passing here qualifies a candidate for Phase 5 robust "
            "validation, not for use."
        ),
        "results": results,
    }
