"""Output schema check: the record may contain only categories, flags, intervals,
identifiers, hashes and declared constants/operational counters - no raw statistics."""

import re

CATEGORY_RE = re.compile(r"^(2\^2[0-6]|>2\^26|UNRESOLVED|NOT_COMPUTED)$")
HEX_RE = re.compile(r"^[0-9a-f]{7,64}$")
NUMERIC_STR_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")

# paths (dot-joined keys) where numbers are allowed: declared constants and
# operational counters (not statistics of g, d or y)
ALLOWED_NUMBER_PATHS = {
    "caps.max_generated_sessions",
    "caps.max_wall_clock_hours",
    "caps.internal_stop_minutes",
    "provisional_dg_only_values.K4_a_calibration_tolerance",
    "operational.generated_sessions",
    "operational.elapsed_minutes",
    "spec.thresholds.min_batches_b",
    "spec.thresholds.min_batches_2b",
    "spec.thresholds.batch_tau_multiplier",
    "spec.thresholds.stability_low",
    "spec.thresholds.stability_high",
    "spec.thresholds.consistency_level",
}
ALLOWED_NUMERIC_STRING_PATHS = {"spec.s_grid", "spec.k21_levels"}
INT_LEAF_KEYS = {
    "units_total",
    "units_degenerate",
    "units_long_memory_unresolved",
    "units_stability_fail",
    "units_consistency_fail",
    "units_cross_unreachable",
    "new_interval",
    "comp_interval",
    "units_considered",
    "log2_n_max_used",
}


def check(obj, path=""):
    """Return a list of violations (empty = pass)."""
    errors = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errors.append(f"{path}: non-string key")
            errors.extend(check(v, f"{path}.{k}" if path else k))
    elif isinstance(obj, list):
        for v in obj:
            errors.extend(check(v, path))
    elif isinstance(obj, bool) or obj is None:
        pass
    elif isinstance(obj, int):
        leaf = path.rsplit(".", 1)[-1]
        if path not in ALLOWED_NUMBER_PATHS and leaf not in INT_LEAF_KEYS:
            errors.append(f"{path}: integer not allowed here")
    elif isinstance(obj, float):
        if path not in ALLOWED_NUMBER_PATHS:
            errors.append(f"{path}: float not allowed")
    elif isinstance(obj, str):
        if NUMERIC_STR_RE.match(obj) and path not in ALLOWED_NUMERIC_STRING_PATHS:
            errors.append(f"{path}: numeric string not allowed")
    else:
        errors.append(f"{path}: unsupported type")
    return errors
