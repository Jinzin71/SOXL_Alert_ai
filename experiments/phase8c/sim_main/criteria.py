"""Decisions, size criterion, selection, length selection, V criterion and aggregation.

Inputs are bounds, decision counts and the plan's constants only. The truth enters
nowhere here (coverage is counted by the reporting code in shards.py).
"""

import math
import statistics

import numpy as np
from scipy.stats import norm

from .methods import family


def a_binary(lo, m):
    """PASS iff L_alpha > m (FAILED handled by the caller, K8)."""
    return lo > m


def b_three_way(lo, hi, m):
    """Report-only format b: 'PASS' if L > m, 'FAIL' if U <= 0, else 'INCONCLUSIVE'."""
    if lo > m:
        return "PASS"
    if hi <= 0:
        return "FAIL"
    return "INCONCLUSIVE"


def size_rate(pass_n, failed_n, reps):
    """K8: FAILED counts as PASS for size."""
    return (pass_n + failed_n) / reps


def power_rate(pass_n, reps):
    """K8: FAILED counts as not-PASS for power (pass_n excludes FAILED)."""
    return pass_n / reps


def cell_size_limit(alpha, tau, gamma, k_l, n_c):
    zq = norm.ppf(1.0 - gamma / k_l)
    p = alpha + tau
    return p + zq * math.sqrt(p * (1.0 - p) / n_c)


def size_criterion(null_cells, alpha, tau, gamma):
    """null_cells: list of dicts {cell_id, pass, failed, reps} (decision a at alpha, m).
    R2 boundary pooled with pooled margin none; FAILED share > 1% -> inadmissible."""
    k_l = len(null_cells)
    rates, worst_excess, failed_bad = [], -1.0, []
    per_cell_ok = True
    for c in null_cells:
        s = size_rate(c["pass"], c["failed"], c["reps"])
        lim = cell_size_limit(alpha, tau, gamma, k_l, c["reps"])
        rates.append(s)
        worst_excess = max(worst_excess, s - lim)
        if s > lim:
            per_cell_ok = False
        if c["failed"] / c["reps"] > 0.01:
            failed_bad.append(c["cell_id"])
    pooled = sum(rates) / k_l
    ok = per_cell_ok and pooled <= alpha + tau and not failed_bad
    return {
        "pass": ok,
        "per_cell_pass": per_cell_ok,
        "max_size": max(rates),
        "pooled_mean": pooled,
        "pooled_pass": pooled <= alpha + tau,
        "worst_excess_over_limit": worst_excess,
        "failed_share_over_1pct": failed_bad,
        "K_L": k_l,
    }


def wilson_lower(p_hat, n, level):
    """One-sided Wilson lower bound at `level`."""
    zq = norm.ppf(level)
    den = 1.0 + zq * zq / n
    centre = p_hat + zq * zq / (2 * n)
    half = zq * math.sqrt(p_hat * (1.0 - p_hat) / n + zq * zq / (4 * n * n))
    return (centre - half) / den


def type7_quantile(values, prob):
    return float(np.quantile(np.asarray(values, dtype=float), prob, method="linear"))


def size_adjusted_threshold(boundary_lo_minus_m, alpha):
    """c_M,L = (1 - alpha) type-7 quantile of (L_alpha - m) over all stage-S replicates
    of the SIZE_BOUNDARY cells; FAILED replicates enter as +inf (K8: counted as PASS)."""
    v = np.where(np.isfinite(boundary_lo_minus_m), boundary_lo_minus_m, np.inf)
    return type7_quantile(v, 1.0 - alpha)


def aggregate_median(rates):
    """U9: median over scenario cells (STRUCTURALLY_UNREACHABLE already excluded)."""
    return statistics.median(rates)


def tie_threshold(p_lead, reps):
    return math.sqrt(2.0 * p_lead * (1.0 - p_lead) / reps)


def _best(cands, power, order, reps):
    """Highest ranking power; ties (within the threshold of the leader) go to the
    earliest method in the K9 order."""
    if not cands:
        return None, []
    lead = max(cands, key=lambda m: (power[m], -order.index(m)))
    thr = tie_threshold(power[lead], reps)
    # the leader always belongs to its own tie set: with power exactly 0 or 1 the
    # threshold is 0 and the strict inequality alone would leave the set empty
    tied = [m for m in cands if m == lead or abs(power[m] - power[lead]) < thr]
    return min(tied, key=order.index), sorted(tied, key=order.index)


def select(admissible, power, order, reps_scenario):
    """primary_selection_rule steps 3-5. Returns dict(primary, sensitivity, status, ties)."""
    if not admissible:
        return {"primary": None, "sensitivity": None, "status": "NO_METHOD", "ties": []}
    primary, ties = _best(admissible, power, order, reps_scenario)
    other = [m for m in admissible if family(m) != family(primary)]
    sens, _ = _best(other, power, order, reps_scenario)
    if sens is None:
        same = [m for m in admissible if m != primary]
        sens, _ = _best(same, power, order, reps_scenario)
    status = "SELECTED" if sens is not None else "NO_SENSITIVITY_METHOD"
    return {"primary": primary, "sensitivity": sens, "status": status, "ties": ties}


def choose_length(per_length, u6):
    """A_plus_B (C): shortest length whose primary passes size in C and whose median of
    per-cell Wilson lower bounds >= U6. per_length: {L: {size_pass, median_wilson}}."""
    for length in sorted(per_length):
        r = per_length[length]
        if r["size_pass"] and r["median_wilson"] is not None and r["median_wilson"] >= u6:
            return length
    return None


def v_power_limit(u6, reps_v):
    return u6 - 1.645 * math.sqrt(u6 * (1.0 - u6) / reps_v)


def v_status(size_ok, median_power, u6, reps_v):
    if not size_ok:
        return "SIZE_NOT_CONFIRMED"
    if median_power < v_power_limit(u6, reps_v):
        return "TARGET_NOT_CONFIRMED"
    return "CONFIRMED"


def reachable(cells):
    return [c for c in cells if c["generator_status"] == "OK"]
