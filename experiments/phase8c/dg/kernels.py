"""SIM-DG-1 shared kernels: synthetic latent processes, event probability, calibrated
predictions and distortions.

Scope (approval SIM-DG-1): no label (y) sampling, no loss differential d, no window
means of d, no SE_win, no uncertainty methods, no decision functions. Only latent
paths z (and regimes R), the event probability pi and model predictions p are built.

Definitions follow experiments/phase8c/sim_plan_v2_3.json (processes, models,
degradation_scenarios) per the approval's supplementary conditions.
"""

import json
import math
from pathlib import Path

import numpy as np
from numpy.polynomial.hermite_e import hermegauss
from scipy.signal import lfilter

PLAN_PATH = Path(__file__).resolve().parents[1] / "sim_plan_v2_3.json"

OBS_NOISE_SD = 0.5  # G(s = 0.5): x_t = z_t + N(0, s^2)
Q_CAP = 0.5
RS_RHO = 0.97
RS_SIGMA = 0.6
RS_KAPPA = 3.0
RS_RATE = 0.13
RS_SHARE = 0.25
D2_RISK_FACTOR = 1.5

FAMILIES = ("F1", "F2", "F3", "F4")

# DG-1 strength levels (R2.1 section 3.2)
DG1_STRENGTHS = {
    "F1": (1.15, 1.4, 2.0),
    "F2": (0.87, 0.71, 0.5),
    "F3": (1.15, 1.4, 2.0),
    "F4": (0.87, 0.71, 0.5),
}

# DG-2 21-point strength grids, index 0 = neutral (implementation constants,
# fixed before execution; grid points are design constants, not data).
DG2_GRID = {
    "F1": tuple(float(v) for v in np.exp(np.linspace(0.0, math.log(4.0), 21))),
    "F2": tuple(float(v) for v in np.exp(np.linspace(0.0, -math.log(4.0), 21))),
    "F3": tuple(float(v) for v in np.linspace(1.0, 3.0, 21)),
    "F4": tuple(float(v) for v in np.linspace(1.0, 0.0, 21)),
}
DG2_GRID_ID = "F1:exp(lin(0,ln4,21)) F2:exp(lin(0,-ln4,21)) F3:lin(1,3,21) F4:lin(1,0,21)"

# H0_cross pairs (new-model family, comparator family)
CROSS_PAIRS = (("F1", "F2"), ("F3", "F4"), ("F1", "F4"), ("F2", "F3"))


def load_processes(plan_path=PLAN_PATH):
    """Main processes P01-P10 from the v2.3 plan JSON (read only)."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    pr = plan["processes"]
    out = {}
    for c in pr["ar1_family"]["conditions"]:
        out[c["id"]] = {
            "kind": "ar",
            "rho": float(c["rho"]),
            "rate": float(c["rate"]),
            "sigma": float(c["sigma"]),
        }
    rs = pr["regime_switching"]
    definition = rs["definition"]
    for token in (
        "kappa 3",
        "rate 0.13",
        "rho 0.97 sigma 0.6",
        "stationary turbulent share 0.25",
    ):
        if token not in definition:
            raise ValueError("regime definition changed: " + token)
    for c in rs["conditions"]:
        out[c["id"]] = {
            "kind": "rs",
            "rho": RS_RHO,
            "rate": RS_RATE,
            "sigma": RS_SIGMA,
            "kappa": RS_KAPPA,
            "p_tc": float(c["p_turb_to_calm"]),
            "p_ct": float(c["p_calm_to_turb"]),
        }
    if "G(s = 0.5)" not in plan["models"]["new"]:
        raise ValueError("model definition changed")
    return out


def gen_regimes(rng, n, p_ct, p_tc):
    """Two-state Markov regime path; start from the stationary distribution
    (U14 proposed clarification, DG-only provisional)."""
    share = p_ct / (p_ct + p_tc)
    state = 1 if rng.random() < share else 0
    out = np.empty(n, dtype=np.int8)
    pos = 0
    while pos < n:
        p_leave = p_tc if state == 1 else p_ct
        length = int(rng.geometric(p_leave))
        out[pos : pos + length] = state
        pos += length
        state = 1 - state
    return out


def gen_latent(rng, n, proc):
    """Stationary AR(1) z with N(0,1) marginal; regimes independent of z."""
    rho = proc["rho"]
    sd = math.sqrt(1.0 - rho * rho)
    x = sd * rng.standard_normal(n)
    x[0] = rng.standard_normal()
    z = lfilter([1.0], [1.0, -rho], x)
    if proc["kind"] == "rs":
        r = gen_regimes(rng, n, proc["p_ct"], proc["p_tc"])
    else:
        r = np.zeros(n, dtype=np.int8)
    return z, r


def q_values(z, r, a, proc, shift=None):
    base = a * np.exp(proc["sigma"] * z - proc["sigma"] ** 2 / 2.0)
    if proc["kind"] == "rs":
        base = base * (1.0 + (proc["kappa"] - 1.0) * r)
    if shift is not None:
        base = base * shift
    return np.minimum(Q_CAP, base)


def event_prob(q):
    """pi_t = 1 - prod_{j=1..3}(1 - q_{t+j}); q has length n + 3, result length n."""
    return 1.0 - (1.0 - q[1:-2]) * (1.0 - q[2:-1]) * (1.0 - q[3:])


class Predictor:
    """Population-calibrated prediction p(x, R) = E[pi_t | x_t (, R_t)], computed by
    deterministic Gauss-Hermite quadrature over the latent path (no sampling)."""

    def __init__(self, proc, a, n_z=3601, zmax=9.0, n_gh=48, n_x=4801, xmax=12.0):
        nodes, weights = hermegauss(n_gh)
        weights = weights / math.sqrt(2.0 * math.pi)
        zg = np.linspace(-zmax, zmax, n_z)
        rho = proc["rho"]
        sd = math.sqrt(1.0 - rho * rho)
        sigma = proc["sigma"]
        if proc["kind"] == "rs":
            nr = 2
            p_ct, p_tc = proc["p_ct"], proc["p_tc"]
            trans = np.array([[1.0 - p_ct, p_ct], [p_tc, 1.0 - p_tc]])
            factors = (1.0, proc["kappa"])
        else:
            nr = 1
            trans = np.array([[1.0]])
            factors = (1.0,)
        pts = rho * zg[:, None] + sd * nodes[None, :]

        def expect(f):
            return (np.interp(pts, zg, f) * weights[None, :]).sum(axis=1)

        qg = [
            np.minimum(Q_CAP, a * np.exp(sigma * zg - sigma**2 / 2.0) * factors[r])
            for r in range(nr)
        ]

        def step(w_next):
            ew = [expect(w_next[rp]) for rp in range(nr)]
            return [sum(trans[r, rp] * ew[rp] for rp in range(nr)) for r in range(nr)]

        w3 = [1.0 - qg[r] for r in range(nr)]
        s3 = step(w3)
        w2 = [(1.0 - qg[r]) * s3[r] for r in range(nr)]
        s2 = step(w2)
        w1 = [(1.0 - qg[r]) * s2[r] for r in range(nr)]
        p0 = step(w1)
        epi = [1.0 - p0[r] for r in range(nr)]
        v = OBS_NOISE_SD**2
        post_sd = math.sqrt(v / (1.0 + v))
        xg = np.linspace(-xmax, xmax, n_x)
        post_pts = xg[:, None] / (1.0 + v) + post_sd * nodes[None, :]
        self.xg = xg
        self.tab = [
            (np.interp(post_pts, zg, epi[r]) * weights[None, :]).sum(axis=1) for r in range(nr)
        ]
        self.nr = nr

    def __call__(self, x, r):
        if self.nr == 1:
            return np.interp(x, self.xg, self.tab[0])
        out = np.empty_like(x)
        for reg in range(self.nr):
            m = r == reg
            out[m] = np.interp(x[m], self.xg, self.tab[reg])
        return out


def distort(p, family, strength, rate):
    p = np.clip(p, 1e-12, 1.0 - 1e-12)
    if family in ("F1", "F2"):
        o = p / (1.0 - p) * strength
        return o / (1.0 + o)
    lr = math.log(rate / (1.0 - rate))
    lp = np.log(p / (1.0 - p))
    return 1.0 / (1.0 + np.exp(-(lr + strength * (lp - lr))))


def window_shift(n_rows, window):
    """D2 risk factor per row: 1.5 in the second half of each window (onset n/2)."""
    pos = np.arange(n_rows) % window
    return np.where(pos >= window // 2, D2_RISK_FACTOR, 1.0)


def window_second_half(n_rows, window):
    pos = np.arange(n_rows) % window
    return pos >= window // 2


def build_base(rng, n, proc, a, predictor, info, shift_window=None):
    """Latent path, pi and the two base predictions for one population.
    Returns (pi, p_new_base, p_comp_base). shift_window applies the D2 risk shift."""
    z, r = gen_latent(rng, n + 3, proc)
    shift = window_shift(n + 3, shift_window) if shift_window else None
    q = q_values(z, r, a, proc, shift)
    pi = event_prob(q)
    zn, rn = z[:n], r[:n]
    p_new = predictor(zn + OBS_NOISE_SD * rng.standard_normal(n), rn)
    if info == "shared":
        p_comp = p_new
    else:
        p_comp = predictor(zn + OBS_NOISE_SD * rng.standard_normal(n), rn)
    return pi, p_new, p_comp


def truth_terms(p_t7, p_new, pi):
    """g_t = (p_T7 - pi)^2 - (p_new - pi)^2 (Rao-Blackwellized; uses no y)."""
    return (p_t7 - pi) ** 2 - (p_new - pi) ** 2
