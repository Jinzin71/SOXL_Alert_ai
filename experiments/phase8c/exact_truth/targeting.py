"""Deterministic strength targeting on the core ranges (decision record section 12).

Core ranges (index 0 of each 21-point grid is the neutral strength):
  F1 odds x k, k in [1, 4]; F2 odds x k, k in [1/4, 1]  (together k in [1/4, 4])
  F3 logit spread x c, c in [1, 3]; F4 logit spread x c, c in [0, 1]

Rule (applied identically to D0, D1, D2, cross-null comparators and sensitivity
cells): evaluate T on the 21-point grid, take the grid minimum, and solve
T(k) = target on the segment from the minimum to the end of the range. That
segment must be strictly increasing on the grid (else NON_MONOTONE). A target
outside [T(minimum), T(end)] is STRUCTURALLY_UNREACHABLE. The root is found by
bisection inside the bracketing grid interval, which is also checked for
monotonicity on REFINE interior points.
"""

import math

import numpy as np

GRID_POINTS = 21
REFINE = 9
ROOT_TOL = 1e-12

GRIDS = {
    "F1": tuple(float(v) for v in np.exp(np.linspace(0.0, math.log(4.0), GRID_POINTS))),
    "F2": tuple(float(v) for v in np.exp(np.linspace(0.0, -math.log(4.0), GRID_POINTS))),
    "F3": tuple(float(v) for v in np.linspace(1.0, 3.0, GRID_POINTS)),
    "F4": tuple(float(v) for v in np.linspace(1.0, 0.0, GRID_POINTS)),
}
GRID_ID = "F1:exp(lin(0,ln4,21)) F2:exp(lin(0,-ln4,21)) F3:lin(1,3,21) F4:lin(1,0,21)"

OK = "OK"
NON_MONOTONE = "NON_MONOTONE"
STRUCTURALLY_UNREACHABLE = "STRUCTURALLY_UNREACHABLE"


def _param(family, u):
    """Strength at position u in [0, 1] along the family's grid (log scale for odds)."""
    if family == "F1":
        return math.exp(u * math.log(4.0))
    if family == "F2":
        return math.exp(-u * math.log(4.0))
    if family == "F3":
        return 1.0 + 2.0 * u
    if family == "F4":
        return 1.0 - u
    raise ValueError(family)


def solve(curve, family, target):
    """curve(k) -> truth. Returns dict(status, strength, grid_min_index, min_negative)."""
    us = [i / (GRID_POINTS - 1) for i in range(GRID_POINTS)]
    vals = [curve(_param(family, u)) for u in us]
    i_min = int(np.argmin(vals))
    seg = vals[i_min:]
    out = {"grid_min_index": i_min, "min_negative": bool(vals[i_min] < 0.0)}
    if any(b <= a for a, b in zip(seg, seg[1:], strict=False)):
        return {**out, "status": NON_MONOTONE, "strength": None}
    if not seg[0] <= target <= seg[-1]:
        return {**out, "status": STRUCTURALLY_UNREACHABLE, "strength": None}
    j = i_min + int(np.searchsorted(np.asarray(seg), target, side="left"))
    if vals[j] == target:
        return {**out, "status": OK, "strength": _param(family, us[j])}
    lo_u, hi_u = us[j - 1], us[j]
    inner = [
        curve(_param(family, lo_u + (hi_u - lo_u) * t / (REFINE + 1))) for t in range(1, REFINE + 1)
    ]
    chain = [vals[j - 1]] + inner + [vals[j]]
    if any(b <= a for a, b in zip(chain, chain[1:], strict=False)):
        return {**out, "status": NON_MONOTONE, "strength": None}
    f_lo = vals[j - 1] - target
    for _ in range(200):
        mid = 0.5 * (lo_u + hi_u)
        if not lo_u < mid < hi_u or hi_u - lo_u < ROOT_TOL:
            break
        f_mid = curve(_param(family, mid)) - target
        if (f_mid < 0.0) == (f_lo < 0.0):
            lo_u, f_lo = mid, f_mid
        else:
            hi_u = mid
    return {**out, "status": OK, "strength": _param(family, 0.5 * (lo_u + hi_u))}
