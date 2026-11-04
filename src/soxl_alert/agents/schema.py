"""Structured proposal / critique / revision records and their validation.

A proposal must carry every field the plan (section 5) lists, and its acceptance criterion must
be machine-checkable so that Python, not opinion, decides.
"""

from __future__ import annotations

MODEL_FAMILIES = ("rule_vol", "logreg", "random_forest", "lightgbm", "xgboost")
SCENARIOS = ("close_fixed", "barrier_fixed", "close_vol", "barrier_vol")
HORIZONS = (1, 3, 5)
DIRECTIONS = ("up", "down")
BASELINES = ("naive", "rule_vol", "logreg_all", "best_phase3")
METRICS = ("pr_auc",)
CRITIQUE_CATEGORIES = (
    "leakage",
    "overfit",
    "label",
    "sample_size",
    "late_signal",
    "calibration",
    "selection_bias",
    "reproducibility",
    "mechanism",
    "other",
)
SEVERITIES = ("blocking", "major", "minor")

PROPOSAL_FIELDS = (
    "id",
    "role",
    "hypothesis",
    "target",
    "features",
    "model_family",
    "parameters",
    "expected_mechanism",
    "failure_modes",
    "validation_plan",
    "acceptance_criterion",
    "evidence",
)

# Bounded parameter ranges (no free-form models): keeps candidates cheap and comparable.
PARAM_BOUNDS = {
    "logreg": {"C": (0.001, 10.0)},
    "random_forest": {
        "n_estimators": (100, 1000),
        "min_samples_leaf": (5, 200),
        "max_depth": (2, 20),
    },
    "lightgbm": {
        "n_estimators": (50, 1000),
        "learning_rate": (0.005, 0.2),
        "num_leaves": (4, 63),
        "min_child_samples": (10, 300),
        "reg_lambda": (0.0, 50.0),
    },
    "xgboost": {
        "n_estimators": (50, 1000),
        "learning_rate": (0.005, 0.2),
        "max_depth": (1, 8),
        "min_child_weight": (1, 100),
        "reg_lambda": (0.0, 50.0),
    },
    "rule_vol": {},
}


class ProposalError(ValueError):
    pass


def validate_proposal(p: dict, feature_names: set[str]) -> list[str]:
    """Return a list of problems (empty = valid)."""
    errs = [f"missing field '{f}'" for f in PROPOSAL_FIELDS if f not in p]
    if errs:
        return errs
    t = p["target"]
    if not isinstance(t, dict):
        return ["target must be an object {scenario, horizon, direction}"]
    if t.get("scenario") not in SCENARIOS:
        errs.append(f"target.scenario must be one of {SCENARIOS}")
    if t.get("horizon") not in HORIZONS:
        errs.append(f"target.horizon must be one of {HORIZONS}")
    if t.get("direction") not in DIRECTIONS:
        errs.append(f"target.direction must be one of {DIRECTIONS}")
    fam = p["model_family"]
    if fam not in MODEL_FAMILIES:
        errs.append(f"model_family must be one of {MODEL_FAMILIES}")
    feats = p["features"]
    if feats != "all":
        if not isinstance(feats, list) or not feats:
            errs.append("features must be 'all' or a non-empty list")
        else:
            unknown = sorted(set(feats) - feature_names)
            if unknown:
                errs.append(f"unknown features {unknown}")
    params = p["parameters"] if isinstance(p["parameters"], dict) else None
    if params is None:
        errs.append("parameters must be an object")
    elif fam in PARAM_BOUNDS:
        for k, v in params.items():
            if k not in PARAM_BOUNDS[fam]:
                errs.append(f"parameter '{k}' not allowed for {fam}")
                continue
            lo, hi = PARAM_BOUNDS[fam][k]
            if not isinstance(v, (int, float)) or not lo <= v <= hi:
                errs.append(f"parameter {k}={v} outside [{lo}, {hi}]")
    for f in ("failure_modes", "evidence"):
        if not isinstance(p[f], list):
            errs.append(f"{f} must be a list")
    ac = p["acceptance_criterion"]
    if not isinstance(ac, dict):
        errs.append("acceptance_criterion must be an object")
    else:
        if ac.get("metric") not in METRICS:
            errs.append(f"acceptance_criterion.metric must be one of {METRICS}")
        if ac.get("baseline") not in BASELINES:
            errs.append(f"acceptance_criterion.baseline must be one of {BASELINES}")
        if not isinstance(ac.get("min_delta"), (int, float)):
            errs.append("acceptance_criterion.min_delta must be a number")
        if not isinstance(ac.get("require_ci_above_zero"), bool):
            errs.append("acceptance_criterion.require_ci_above_zero must be true/false")
        mx = ac.get("max_ece")
        if mx is not None and not isinstance(mx, (int, float)):
            errs.append("acceptance_criterion.max_ece must be a number or null")
        my = ac.get("min_years_better")
        if my is not None and (not isinstance(my, int) or not 0 <= my <= 10):
            errs.append("acceptance_criterion.min_years_better must be an integer 0..10 or null")
    return errs


def validate_critique(c: dict, proposal_ids: set[str]) -> list[str]:
    errs = [f"missing field '{f}'" for f in ("proposal_id", "issues") if f not in c]
    if errs:
        return errs
    if c["proposal_id"] not in proposal_ids:
        errs.append(f"unknown proposal_id {c['proposal_id']}")
    for i, issue in enumerate(c["issues"]):
        if issue.get("category") not in CRITIQUE_CATEGORIES:
            errs.append(f"issue {i}: category must be one of {CRITIQUE_CATEGORIES}")
        if issue.get("severity") not in SEVERITIES:
            errs.append(f"issue {i}: severity must be one of {SEVERITIES}")
        if not issue.get("detail"):
            errs.append(f"issue {i}: detail required")
    return errs
