"""generate() vs exact_truth on NON-PLAN processes: mean of d only (no method, no decision).

Criterion fixed before running (decision record section 14): for every configuration,
z = (mean over replicates of the window mean of d - exact truth) / SE, with SE = sd of
the replicate window means / sqrt(R), must satisfy |z| <= Z_CRIT. The tables of the
generator and the exact truth use the same grid (as in the plan). R = 3000 replicates,
evaluation window n = 64 (onset 32); processes Y1 (AR) and Y2 (regime switching).
"""

import math

import numpy as np
import pytest

from experiments.phase8c.exact_truth.kernels import Exact, Grid
from experiments.phase8c.sim_main.generation import CellSpec, Tables, generate

Z_CRIT = 4.0
REPS = 3000
N = 64
S = 0.5
GRID = Grid(n_z=2001, n_gh=32, n_x=2001)
PROCS = {
    "Y1": {"kind": "ar", "rho": 0.8, "sigma": 0.5, "rate": 0.15},
    "Y2": {
        "kind": "rs",
        "rho": 0.85,
        "sigma": 0.5,
        "rate": 0.15,
        "kappa": 2.5,
        "p_ct": 0.02,
        "p_tc": 0.05,
    },
}


@pytest.fixture(scope="module")
def env():
    ex = {p: Exact(PROCS[p], GRID) for p in PROCS}
    return ex, Tables(PROCS, {p: ex[p].a for p in PROCS}, grid=GRID)


def spec(name, dyn, info, d, new_kind, comp_kind, nf=None, nk=None, cf=None, ck=None):
    return CellSpec(
        f"T|{dyn}|{info}|{name}|x|{d}|{N}", dyn, N, info, d, new_kind, comp_kind, nf, nk, cf, ck
    )


CONFIGS = [
    (
        "D0",
        lambda e: spec("D0", "Y1", "different", "D0", "obs", "obs", cf="F1", ck=1.6),
        lambda x: x["Y1"].truth_d0(S, "F1", 1.6),
    ),
    (
        "D1",
        lambda e: spec("D1", "Y2", "different", "D1", "obs", "obs", cf="F3", ck=1.8),
        lambda x: x["Y2"].truth_d1(S, "F3", 1.8, N),
    ),
    (
        "D2_distorted",
        lambda e: spec("D2", "Y1", "different", "D2", "obs", "obs", cf="F1", ck=2.5),
        lambda x: x["Y1"].truth_d2(S, N, "F1", 2.5),
    ),
    (
        "D2_null",
        lambda e: spec("D2n", "Y2", "different", "D2", "obs", "obs"),
        lambda x: x["Y2"].truth_d2(S, N),
    ),
    (
        "cross",
        lambda e: spec("X", "Y2", "shared", "D0", "obs", "obs", nf="F1", nk=1.5, cf="F2", ck=0.7),
        lambda x: x["Y2"].truth_cross(S, "F1", 1.5, "F2", 0.7),
    ),
    (
        "D3",
        lambda e: spec("D3", "Y1", "different", "D3", "obs_s2", "obs", cf="F1", ck=2.0),
        lambda x: x["Y1"].truth_d3(S, "F1", 2.0, 2.0),
    ),
    (
        "regime_unobserved_both",
        lambda e: spec("U", "Y2", "different", "D0", "unobs", "unobs", cf="F3", ck=1.7),
        lambda x: x["Y2"].truth_unobserved_both(S, "F3", 1.7),
    ),
    (
        "new_only_observes",
        lambda e: spec("O", "Y2", "different", "D0", "obs", "unobs"),
        lambda x: x["Y2"].truth_new_only_observes(S),
    ),
]


@pytest.mark.parametrize("name,mk,truth", CONFIGS, ids=[c[0] for c in CONFIGS])
def test_mean_d_matches_exact_truth(env, name, mk, truth):
    ex, tables = env
    sp = mk(None)
    d, _ = generate(sp, tables, "f" * 64, "C", list(range(REPS)))
    wm = d.mean(axis=1)
    se = wm.std(ddof=1) / math.sqrt(REPS)
    z = (wm.mean() - truth(ex)) / se
    assert np.isfinite(z) and abs(z) <= Z_CRIT, f"{name}: z = {z:.2f}"
