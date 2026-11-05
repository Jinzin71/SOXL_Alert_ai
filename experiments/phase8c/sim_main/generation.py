"""Replicate generation (replicate_layout) and the loss differential d.

A replicate: burn-in 200, development 1500, gap 5, evaluation n, label lookahead 3.
Latent z AR(1) and regimes R start stationary (U14). Label shocks are
Bernoulli(q_t); y_t = 1 iff a shock occurs on t+1..t+3. Predictions are linear
interpolations of the base-grid p0 / p0u tables that define the truth (same grid,
same interpolation). The truth itself is never read here.
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy.signal import lfilter

from ..exact_truth.kernels import Exact, Grid, base_q, distort
from ..generator import cells as gcells
from .common import replicate_seed, rng

BURN_IN = 200
DEVELOPMENT = 1500
DEV_LABEL_ROWS = 1497
GAP = 5
LOOKAHEAD = 3
RISK_SHIFT = 1.5
S_OBS = 0.5
S_NEW_D3 = 2.0
D3_STRENGTH = 2.0
BASE_GRID = Grid(n_z=8001, n_gh=64, n_x=8001)


@dataclass(frozen=True)
class CellSpec:
    cell_id: str
    dynamics: str
    n: int
    information: str
    degradation: str
    new_kind: str  # "obs" (p0(x, R)), "unobs" (p0u(x)), "obs_s2" (p0 with s = 2)
    comp_kind: str  # "obs" or "unobs"
    new_family: str | None
    new_strength: float | None
    comp_family: str | None
    comp_strength: float | None


def spec_for(cell, truth_problems):
    """Distortion strengths come from the generator's strength table (never truths)."""
    block, pid, info, fam, target, d, n = cell["cell_id"].split("|")
    n = int(n)
    dyn = gcells.dynamics_of(pid)

    def k(pid_):
        return truth_problems[pid_]["strength"]

    base = dict(cell_id=cell["cell_id"], dynamics=dyn, n=n, information=info, degradation=d)
    if block == "Z" and "-" in fam:
        a, b = fam.split("-")
        return CellSpec(
            **base,
            new_kind="obs",
            comp_kind="obs",
            new_family=a,
            new_strength=k(f"D0|{pid}|{a}|0.001"),
            comp_family=b,
            comp_strength=k(f"D0|{pid}|{b}|0.001"),
        )
    if block == "D3":
        return CellSpec(
            **base,
            new_kind="obs_s2",
            comp_kind="obs",
            new_family=None,
            new_strength=None,
            comp_family="F1",
            comp_strength=D3_STRENGTH,
        )
    if block == "SX" and pid == "X06":
        return CellSpec(
            **base,
            new_kind="obs",
            comp_kind="unobs",
            new_family=None,
            new_strength=None,
            comp_family=None,
            comp_strength=None,
        )
    kind = "unobs" if pid == "X05" else "obs"
    if fam == "none":
        return CellSpec(
            **base,
            new_kind=kind,
            comp_kind=kind,
            new_family=None,
            new_strength=None,
            comp_family=None,
            comp_strength=None,
        )
    if block == "SX":
        prob = f"SX|{pid}|{fam}|{target}"
    elif d == "D0":
        prob = f"D0|{pid}|{fam}|{target}"
    else:
        prob = f"{d}|{pid}|{fam}|{target}|{n}"
    return CellSpec(
        **base,
        new_kind=kind,
        comp_kind=kind,
        new_family=None,
        new_strength=None,
        comp_family=fam,
        comp_strength=k(prob),
    )


class Tables:
    """p0 tables per process dynamics on the base grid (a from the generator's table)."""

    def __init__(self, processes, a_values, grid=BASE_GRID):
        self.processes, self.a_values, self.grid = processes, a_values, grid
        self._ex = {}

    def exact(self, dyn):
        if dyn not in self._ex:
            self._ex[dyn] = Exact(self.processes[dyn], self.grid, a=self.a_values[dyn])
        return self._ex[dyn]

    def table(self, dyn, kind):
        ex = self.exact(dyn)
        s = S_NEW_D3 if kind == "obs_s2" else S_OBS
        if kind == "unobs":
            return ex.xgrid(s), [ex.p0u_tab(s)]
        return ex.xgrid(s), ex.p0_tab(s)


def _regimes(u, proc):
    """Stationary two-state chain from one uniform per row: R_0 = [u_0 < share];
    switch at t if u_t < P(leave R_{t-1})."""
    reps, rows = u.shape
    r = np.zeros((reps, rows), dtype=np.int8)
    if proc["kind"] != "rs":
        return r
    p_ct, p_tc = proc["p_ct"], proc["p_tc"]
    r[:, 0] = u[:, 0] < p_ct / (p_ct + p_tc)
    for t in range(1, rows):
        prev = r[:, t - 1]
        leave = np.where(prev == 1, u[:, t] < p_tc, u[:, t] < p_ct)
        r[:, t] = np.where(leave, 1 - prev, prev)
    return r


def _interp(xg, tabs, x, r):
    if len(tabs) == 1:
        return np.interp(x.ravel(), xg, tabs[0]).reshape(x.shape)
    out = np.interp(x.ravel(), xg, tabs[0]).reshape(x.shape)
    hi = np.interp(x.ravel(), xg, tabs[1]).reshape(x.shape)
    return np.where(r == 1, hi, out)


def generate(spec, tables, plan_sha, stage, reps):
    """d for replicates `reps` (list of ints) of one cell; also the naive Brier-skill
    indicator (BS_new >= BS_naive) used only for the D3 report. Returns (d, skill_le_0)."""
    proc = tables.processes[spec.dynamics]
    a = tables.a_values[spec.dynamics]
    n = spec.n
    rows = BURN_IN + DEVELOPMENT + GAP + n + LOOKAHEAD
    ev0 = BURN_IN + DEVELOPMENT + GAP
    rho = proc["rho"]
    e = np.empty((len(reps), rows))
    ur = np.empty((len(reps), rows))
    us = np.empty((len(reps), rows))
    en = np.empty((len(reps), n))
    ec = np.empty((len(reps), n))
    for i, rep in enumerate(reps):
        g = rng(replicate_seed(plan_sha, stage, spec.cell_id, rep))
        e[i] = g.standard_normal(rows)
        ur[i] = g.random(rows)
        us[i] = g.random(rows)
        en[i] = g.standard_normal(n)
        ec[i] = g.standard_normal(n)
    e[:, 1:] *= math.sqrt(1.0 - rho * rho)
    z = lfilter([1.0], [1.0, -rho], e, axis=1)
    r = _regimes(ur, proc)
    mult = 1.0
    if spec.degradation == "D2":
        mult = np.where(np.arange(rows) >= ev0 + n // 2, RISK_SHIFT, 1.0)[None, :]
    q = base_q(z, r, a, proc, mult)
    shock = (us < q).astype(np.int8)
    # y_t = 1 iff any shock on t+1..t+3
    win = shock[:, 1:-2] | shock[:, 2:-1] | shock[:, 3:]
    y_dev = win[:, BURN_IN : BURN_IN + DEV_LABEL_ROWS]
    y = win[:, ev0 : ev0 + n].astype(float)
    zn, rn = z[:, ev0 : ev0 + n], r[:, ev0 : ev0 + n]
    s_new = S_NEW_D3 if spec.new_kind == "obs_s2" else S_OBS
    xn = zn + s_new * en
    xc = xn if spec.information == "shared" else zn + S_OBS * ec
    xg_n, tab_n = tables.table(spec.dynamics, spec.new_kind)
    xg_c, tab_c = tables.table(spec.dynamics, spec.comp_kind)
    pn = _interp(xg_n, tab_n, xn, rn)
    pc = _interp(xg_c, tab_c, xc, rn)
    rate = proc["rate"]
    if spec.new_family is not None:
        pn = distort(pn, spec.new_family, spec.new_strength, rate)
    if spec.comp_family is not None:
        dist = distort(pc, spec.comp_family, spec.comp_strength, rate)
        if spec.degradation in ("D1", "D2"):
            after = (np.arange(n) >= n // 2)[None, :]
            pc = np.where(after, dist, pc)
        else:
            pc = dist
    d = (pc - y) ** 2 - (pn - y) ** 2
    naive = y_dev.mean(axis=1, keepdims=True)
    skill_le_0 = ((pn - y) ** 2).mean(axis=1) >= ((naive - y) ** 2).mean(axis=1)
    return d, skill_le_0
