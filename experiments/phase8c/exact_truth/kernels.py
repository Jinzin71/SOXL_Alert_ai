"""Exact (deterministic) truth of dB for P8C-SIM cells: method-verification kernels.

Key identity: if m = E[pi | info] and a forecast f is info-measurable, then
E[(f - pi)^2] = E[(f - m)^2] + E[(m - pi)^2]. With p0 = E[pi | x, R] the truth of a
cell is an expectation over (x, R) of functions of p0, computed here by deterministic
grid / Gauss-Hermite quadrature. No label (y) sampling, no d, no SE_win, no
uncertainty methods and no decision functions are used.
"""

import math

import numpy as np
from numpy.polynomial.hermite_e import hermegauss

Q_CAP = 0.5
RISK_SHIFT = 1.5


def gh(n):
    x, w = hermegauss(n)
    return x, w / math.sqrt(2.0 * math.pi)


def normal_pdf(x, sd):
    return np.exp(-0.5 * (x / sd) ** 2) / (sd * math.sqrt(2.0 * math.pi))


class Grid:
    def __init__(self, n_z, n_gh, n_x, zmax=9.0, xsd_mult=9.0):
        self.n_z, self.n_gh, self.n_x = n_z, n_gh, n_x
        self.zmax, self.xsd_mult = zmax, xsd_mult

    def doubled(self):
        return Grid(2 * self.n_z - 1, 2 * self.n_gh, 2 * self.n_x - 1, self.zmax, self.xsd_mult)


def regime_params(proc):
    if proc["kind"] == "rs":
        p_ct, p_tc = proc["p_ct"], proc["p_tc"]
        trans = np.array([[1.0 - p_ct, p_ct], [p_tc, 1.0 - p_tc]])
        stat = np.array([p_tc, p_ct]) / (p_ct + p_tc)
        return trans, stat
    return np.array([[1.0]]), np.array([1.0])


def base_q(z, r, a, proc, mult=1.0):
    b = a * np.exp(proc["sigma"] * z - proc["sigma"] ** 2 / 2.0)
    if proc["kind"] == "rs":
        b = b * np.where(np.asarray(r) == 1, proc["kappa"], 1.0)
    return np.minimum(Q_CAP, b * mult)


def distort(p, family, strength, rate):
    p = np.clip(p, 1e-12, 1.0 - 1e-12)
    if family in ("F1", "F2"):
        o = p / (1.0 - p) * strength
        return o / (1.0 + o)
    lr = math.log(rate / (1.0 - rate))
    lp = np.log(p / (1.0 - p))
    return 1.0 / (1.0 + np.exp(-(lr + strength * (lp - lr))))


def d2_mask(position, window):
    """Risk multipliers for rows t+1..t+3 of a row at evaluation position `position`.

    A replicate holds ONE evaluation window of `window` rows followed by the 3
    label-lookahead rows; onset = window // 2 and every row at or after onset,
    including the lookahead rows past the window, carries the shift (no wrap).
    Only the 3 rows before onset get a partial mask; the last 3 rows a full mask.
    """
    onset = window // 2
    return tuple(RISK_SHIFT if position + j >= onset else 1.0 for j in (1, 2, 3))


class Exact:
    def __init__(self, proc, grid, a=None):
        self.proc = proc
        self.grid = grid
        self.zg = np.linspace(-grid.zmax, grid.zmax, grid.n_z)
        self.nodes, self.w = gh(grid.n_gh)
        rho = proc["rho"]
        sd = math.sqrt(1.0 - rho * rho)
        self.pts = rho * self.zg[:, None] + sd * self.nodes[None, :]
        self.trans, self.stat = regime_params(proc)
        self.nr = self.stat.size
        self._epi = {}
        self._tab = {}
        self.a = self.solve_a() if a is None else a

    def _expect_next(self, f):
        return (np.interp(self.pts, self.zg, f) * self.w[None, :]).sum(axis=1)

    def _step(self, w_next):
        ew = [self._expect_next(w_next[rp]) for rp in range(self.nr)]
        return [sum(self.trans[r, rp] * ew[rp] for rp in range(self.nr)) for r in range(self.nr)]

    def epi(self, mask=(1.0, 1.0, 1.0), a=None):
        """E[pi_t | z_t, R_t] on the z grid, one array per regime."""
        aa = self.a if a is None else a
        key = (mask, aa)
        if key in self._epi:
            return self._epi[key]
        q = [[base_q(self.zg, r, aa, self.proc, m) for r in range(self.nr)] for m in mask]
        w3 = [1.0 - q[2][r] for r in range(self.nr)]
        s3 = self._step(w3)
        w2 = [(1.0 - q[1][r]) * s3[r] for r in range(self.nr)]
        s2 = self._step(w2)
        w1 = [(1.0 - q[0][r]) * s2[r] for r in range(self.nr)]
        p0 = self._step(w1)
        out = [1.0 - p0[r] for r in range(self.nr)]
        if a is None:
            self._epi[key] = out
        return out

    def mean_pi(self, a):
        e = self.epi(a=a)
        dens = normal_pdf(self.zg, 1.0)
        dz = self.zg[1] - self.zg[0]
        return float(sum(self.stat[r] * (e[r] * dens).sum() * dz for r in range(self.nr)))

    def solve_a(self):
        lo, hi = math.log(1e-6), math.log(0.5)
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if not lo < mid < hi:
                break
            if self.mean_pi(math.exp(mid)) < self.proc["rate"]:
                lo = mid
            else:
                hi = mid
        return math.exp(0.5 * (lo + hi))

    def xgrid(self, s):
        xmax = self.grid.xsd_mult * math.sqrt(1.0 + s * s)
        return np.linspace(-xmax, xmax, self.grid.n_x)

    def p0_tab(self, s, mask=(1.0, 1.0, 1.0)):
        """p0(x, R) = E[pi | x, R] (pi with risk mask) on the x grid of noise s."""
        key = (s, mask)
        if key in self._tab:
            return self._tab[key]
        e = self.epi(mask)
        v = s * s
        post_sd = math.sqrt(v / (1.0 + v))
        xg = self.xgrid(s)
        pts = xg[:, None] / (1.0 + v) + post_sd * self.nodes[None, :]
        tabs = [
            (np.interp(pts, self.zg, e[r]) * self.w[None, :]).sum(axis=1) for r in range(self.nr)
        ]
        self._tab[key] = tabs
        return tabs

    def p0u_tab(self, s):
        """E[pi | x] when R is not observed (R independent of x)."""
        tabs = self.p0_tab(s)
        return sum(self.stat[r] * tabs[r] for r in range(self.nr))

    def expect(self, s, per_regime):
        """E over x ~ N(0, 1 + s^2) and stationary R of per_regime[r] (arrays on the x grid)."""
        xg = self.xgrid(s)
        dens = normal_pdf(xg, math.sqrt(1.0 + s * s))
        dx = xg[1] - xg[0]
        return float(sum(self.stat[r] * (per_regime[r] * dens).sum() * dx for r in range(self.nr)))

    # ---- cell truths -------------------------------------------------------
    def loss(self, s, family, strength, observed=True):
        rate = self.proc["rate"]
        if observed:
            t = self.p0_tab(s)
            vals = [(distort(t[r], family, strength, rate) - t[r]) ** 2 for r in range(self.nr)]
        else:
            u = self.p0u_tab(s)
            vals = [(distort(u, family, strength, rate) - u) ** 2] * self.nr
        return self.expect(s, vals)

    def truth_d0(self, s, family, strength):
        return self.loss(s, family, strength)

    def truth_cross(self, s, f_new, k_new, f_comp, k_comp):
        return self.loss(s, f_comp, k_comp) - self.loss(s, f_new, k_new)

    def truth_d1(self, s, family, strength, window):
        frac = (window - window // 2) / window
        return frac * self.loss(s, family, strength)

    def truth_d2(self, s, window, family=None, strength=None):
        """Window truth of D2: risk shift from onset = window // 2 unknown to both
        models; the comparator is additionally distorted only on rows at or after
        onset (decision record section 12, OI-1)."""
        rate = self.proc["rate"]
        base = self.p0_tab(s)
        onset = window // 2
        counts = {}
        for pos in range(window):
            key = (d2_mask(pos, window), family is not None and pos >= onset)
            counts[key] = counts.get(key, 0) + 1
        total = 0.0
        for (m, distorted), c in counts.items():
            pm = self.p0_tab(s, m)
            vals = []
            for r in range(self.nr):
                pt = distort(base[r], family, strength, rate) if distorted else base[r]
                vals.append((pt - pm[r]) ** 2 - (base[r] - pm[r]) ** 2)
            total += c * self.expect(s, vals)
        return total / window

    def var_p0(self, s):
        """Var(p0) = E[p0^2] - rate^2 (E[p0] = E[pi] = rate); the loss of the
        constant forecast `rate`, i.e. F4 at c = 0."""
        t = self.p0_tab(s)
        m1 = self.expect(s, t)
        return self.expect(s, [v * v for v in t]) - m1 * m1

    def mean_p0(self, s):
        return self.expect(s, self.p0_tab(s))

    def truth_d3(self, s, family, strength, s_new):
        sq = self.expect(s, [t**2 for t in self.p0_tab(s)])
        sq_new = self.expect(s_new, [t**2 for t in self.p0_tab(s_new)])
        return self.loss(s, family, strength) - sq + sq_new

    def truth_unobserved_both(self, s, family, strength):
        return self.loss(s, family, strength, observed=False)

    def truth_new_only_observes(self, s):
        sq_obs = self.expect(s, [t**2 for t in self.p0_tab(s)])
        u = self.p0u_tab(s)
        sq_u = self.expect(s, [u**2] * self.nr)
        return sq_obs - sq_u
