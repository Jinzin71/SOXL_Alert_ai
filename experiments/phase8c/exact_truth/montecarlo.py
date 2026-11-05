"""Path Monte Carlo cross-check: mean of g_t = (p_T7 - pi)^2 - (p_new - pi)^2 (no y)."""

import hashlib
import math

import numpy as np
from scipy import fft as sfft
from scipy.signal import lfilter

from .kernels import RISK_SHIFT, base_q, distort


def rng_for(*parts):
    s = "|".join(["exact_truth_check"] + [str(p) for p in parts])
    return np.random.Generator(
        np.random.PCG64(int(hashlib.sha256(s.encode()).hexdigest()[:16], 16))
    )


def gen_latent(rng, n, proc):
    rho = proc["rho"]
    x = math.sqrt(1.0 - rho * rho) * rng.standard_normal(n)
    x[0] = rng.standard_normal()
    z = lfilter([1.0], [1.0, -rho], x)
    if proc["kind"] != "rs":
        return z, np.zeros(n, dtype=np.int8)
    p_ct, p_tc = proc["p_ct"], proc["p_tc"]
    state = 1 if rng.random() < p_ct / (p_ct + p_tc) else 0
    r = np.empty(n, dtype=np.int8)
    pos = 0
    while pos < n:
        length = int(rng.geometric(p_tc if state == 1 else p_ct))
        r[pos : pos + length] = state
        pos += length
        state = 1 - state
    return z, r


def interp_tab(ex, s, tabs, x, r):
    xg = ex.xgrid(s)
    if ex.nr == 1:
        return np.interp(x, xg, tabs[0])
    out = np.empty_like(x)
    for reg in range(ex.nr):
        m = r == reg
        out[m] = np.interp(x[m], xg, tabs[reg])
    return out


def cell_g(ex, cell, n, rng):
    """g_t series for one verification cell (pi from the simulated latent path)."""
    proc, s, kind = ex.proc, cell["s"], cell["kind"]
    rate = proc["rate"]
    z, r = gen_latent(rng, n + 3, proc)
    mult = 1.0
    w = cell.get("window")
    if kind == "D2":
        pos = np.arange(n + 3) % w
        mult = np.where(pos >= w // 2, RISK_SHIFT, 1.0)
    q = base_q(z, r, ex.a, proc, mult)
    pi = 1.0 - (1.0 - q[1:-2]) * (1.0 - q[2:-1]) * (1.0 - q[3:])
    zn, rn = z[:n], r[:n]
    xn = zn + s * rng.standard_normal(n)
    xc = xn if cell["info"] == "shared" else zn + s * rng.standard_normal(n)
    tab = ex.p0_tab(s)
    pn = interp_tab(ex, s, tab, xn, rn)
    pc = interp_tab(ex, s, tab, xc, rn)
    if kind == "D0":
        pt = distort(pc, cell["f"], cell["k"], rate)
    elif kind == "CROSS":
        pn = distort(pn, cell["f_new"], cell["k_new"], rate)
        pt = distort(pc, cell["f_comp"], cell["k_comp"], rate)
    elif kind == "D1":
        half = (np.arange(n) % w) >= w // 2
        pt = np.where(half, distort(pc, cell["f"], cell["k"], rate), pc)
    elif kind == "D2":
        pt = pc if cell.get("f") is None else distort(pc, cell["f"], cell["k"], rate)
    elif kind == "D3":
        pt = distort(pc, cell["f"], cell["k"], rate)
        x2 = zn + cell["s_new"] * rng.standard_normal(n)
        pn = interp_tab(ex, cell["s_new"], ex.p0_tab(cell["s_new"]), x2, rn)
    elif kind == "UNOBS_BOTH":
        u = ex.p0u_tab(s)
        xg = ex.xgrid(s)
        pn = np.interp(xn, xg, u)
        pt = distort(np.interp(xc, xg, u), cell["f"], cell["k"], rate)
    elif kind == "NEW_ONLY_OBS":
        pt = np.interp(xc, ex.xgrid(s), ex.p0u_tab(s))
    else:
        raise ValueError(kind)
    g = (pt - pi) ** 2 - (pn - pi) ** 2
    if w:
        g = g[: (n // w) * w]
    return g


def iact_geyer(x):
    xc = x - x.mean()
    n = xc.size
    size = 1 << (2 * n - 1).bit_length()
    f = sfft.rfft(xc, size)
    acov = sfft.irfft(f * np.conj(f), size)[:n] / n
    if acov[0] <= 0.0:
        return None
    rho = acov / acov[0]
    m = (n - 1) // 2
    gam = rho[0 : 2 * m : 2] + rho[1 : 2 * m + 1 : 2]
    nonpos = np.nonzero(gam <= 0.0)[0]
    k = int(nonpos[0]) if nonpos.size else gam.size
    return max(-1.0 + 2.0 * float(gam[:k].sum()), 1.0)


def batch_se(x, b):
    nb = x.size // b
    means = x[: nb * b].reshape(nb, b).mean(axis=1)
    return float(means.std(ddof=1) / math.sqrt(nb)), nb
