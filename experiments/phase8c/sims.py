"""Phase 8C (approval item A): SIM-1..8 of plan P8C-SIM-v1 (experiments/phase8c/sim_plan.json).

SYNTHETIC DATA ONLY: no market, development or OOS data is read and no model is trained. Every
predictor is computed from the simulated process itself. This script writes per-replicate
statistics; ``analyze.py`` applies the plan's candidates and selection rule to them.

Run: .venv/bin/python experiments/phase8c/sims.py
"""

from __future__ import annotations

import gzip
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from soxl_alert.validation.metrics import pr_auc, reliability

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "sim_plan.json").read_text(encoding="utf-8"))
SEED = PLAN["seed"]
LAY = PLAN["process"]["layout_per_replicate"]
BURN, DEV, GAP, EVAL = LAY["burn_in"], LAY["development"], LAY["gap"], LAY["evaluation"]
EVAL_START = BURN + DEV + GAP
TOTAL = EVAL_START + EVAL
LENGTHS = PLAN["statistics"]["evaluation_lengths"]
BLOCK = PLAN["statistics"]["bootstrap"]["block"]
B = PLAN["statistics"]["bootstrap"]["reps"]
REPS = PLAN["statistics"]["replicates"]["per_stationary_condition"]
CHECKPOINTS = list(range(504, 1009, 63))
GH_T, GH_W = np.polynomial.hermite.hermgauss(40)
GRID = np.linspace(-6, 6, 481)
POP_N = 200_000
MODEL_S = {"G_full": 0.0, "G_mid": 0.5, "G_weak": 1.0, "B_rank": 2.0}


# ----------------------------------------------------------------------------- metrics
def fast_ap(y, p):
    """Average precision with sklearn's tie handling (checked against sklearn in main)."""
    pos = y.sum()
    if pos == 0 or pos == y.size:
        return np.nan
    o = np.argsort(-p, kind="mergesort")
    ys, ps = y[o], p[o]
    last = np.r_[ps[1:] != ps[:-1], True]
    tp = np.cumsum(ys)[last]
    cnt = np.arange(1, y.size + 1)[last]
    rec = tp / pos
    return float(np.sum(np.diff(np.r_[0.0, rec]) * (tp / cnt)))


def ece_fast(y, p, bins=10):
    """Same value as validation.metrics.reliability (checked in main)."""
    n = p.size
    order = np.argsort(p, kind="stable")
    r = np.empty(n)
    r[order] = np.arange(1, n + 1)
    edges = np.quantile(r, np.linspace(0, 1, bins + 1))
    b = np.clip(np.searchsorted(edges, r, side="left") - 1, 0, bins - 1)
    return float(np.abs(np.bincount(b, p, bins) - np.bincount(b, y, bins)).sum() / n)


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-x))


def slopes(Y, P, iters=30):
    """Calibration slope of logistic regression y ~ a + b logit(p), batched over rows."""
    Y = np.atleast_2d(Y).astype(float)
    X = logit(np.atleast_2d(P))
    w0 = np.zeros(Y.shape[0])
    w1 = np.ones(Y.shape[0])
    for _ in range(iters):
        m = expit(w0[:, None] + w1[:, None] * X)
        r = Y - m
        v = m * (1 - m)
        g0, g1 = r.sum(1), (r * X).sum(1)
        h00, h01, h11 = v.sum(1), (v * X).sum(1), (v * X * X).sum(1)
        det = h00 * h11 - h01 * h01
        bad = np.abs(det) < 1e-9
        det = np.where(bad, np.nan, det)
        d0 = (h11 * g0 - h01 * g1) / det
        d1 = (h00 * g1 - h01 * g0) / det
        w0, w1 = w0 + d0, w1 + d1
        step = np.abs(np.r_[d0, d1])
        if not np.isfinite(step).any() or np.nanmax(step) < 1e-10:
            break
    return w1


# ----------------------------------------------------------------------------- process
def latent(rng, n, rho):
    z = np.empty(n)
    z[0] = rng.normal()
    e = rng.normal(size=n) * np.sqrt(1 - rho * rho)
    for i in range(1, n):
        z[i] = rho * z[i - 1] + e[i]
    return z


def shock_prob(z, a, sigma, mult=None):
    q = a * np.exp(sigma * z - sigma * sigma / 2)
    if mult is not None:
        q = q * mult
    return np.minimum(q, 0.5)


def labels_from(u, q):
    s = u < q
    n = s.size - 3
    return (s[1 : n + 1] | s[2 : n + 2] | s[3 : n + 3]).astype(float)


def calibrate_a(rho, sigma, rate):
    rng = np.random.default_rng([SEED, 1])
    z = latent(rng, POP_N + 3, rho)
    u = rng.random(POP_N + 3)
    lo, hi = 1e-5, 0.5
    for _ in range(50):
        mid = (lo + hi) / 2
        if labels_from(u, shock_prob(z, mid, sigma)).mean() < rate:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def event_prob_grid(rho, sigma, a):
    """P(y_t = 1 | z_t = g) on GRID by Monte Carlo with common random numbers."""
    rng = np.random.default_rng([SEED, 2])
    e = rng.normal(size=(20_000, 3)) * np.sqrt(1 - rho * rho)
    keep = np.ones((GRID.size, e.shape[0]))
    z = np.repeat(GRID[:, None], e.shape[0], axis=1)
    for j in range(3):
        z = rho * z + e[None, :, j]
        keep *= 1 - shock_prob(z, a, sigma)
    return 1 - keep.mean(1)


def model_p(z, s, noise, pgrid):
    """Calibrated P(y | x), x = z + s * noise, under the stationary process."""
    if s == 0:
        return np.interp(z, GRID, pgrid)
    x = z + s * noise
    k = 1 / (1 + s * s)
    mu, sd = k * x, np.sqrt(k) * s
    nodes = mu[:, None] + np.sqrt(2) * sd * GH_T[None, :]
    return np.interp(nodes, GRID, pgrid) @ (GH_W / np.sqrt(np.pi))


def distort(p, kind, rate):
    if kind.startswith("B_over") or kind.startswith("B_under"):
        return expit(logit(p) + np.log(float(kind.split("_")[-1])))
    if kind == "B_extreme_0.7":
        return expit(logit(rate) + (logit(p) - logit(rate)) / 0.7)
    if kind == "B_flat_1.4":
        return expit(logit(rate) + (logit(p) - logit(rate)) / 1.4)
    raise ValueError(kind)


def solve_margin_s(pgrid, a, rho, sigma):
    """s_w with population PR-AUC(G(s_w)) = PR-AUC(G(0.5)) - 0.03 and x (1 - 0.15), center."""
    rng = np.random.default_rng([SEED, 3])
    z = latent(rng, POP_N + 3, rho)
    u = rng.random(POP_N + 3)
    noise = rng.normal(size=POP_N + 3)
    y = labels_from(u, shock_prob(z, a, sigma))
    zz, nn = z[:POP_N], noise[:POP_N]
    ref = fast_ap(y, model_p(zz, 0.5, nn, pgrid))

    def solve(target):
        lo, hi = 0.5, 6.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if fast_ap(y, model_p(zz, mid, nn, pgrid)) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    return {"pr_auc_G_mid": ref, "W_abs_0.03": solve(ref - 0.03), "W_rel_0.15": solve(ref * 0.85)}


# ----------------------------------------------------------------------------- statistics
def boot_index(rng, n, reps):
    k = int(np.ceil(n / BLOCK))
    starts = rng.integers(0, n - BLOCK + 1, size=(reps, k))
    idx = (starts[:, :, None] + np.arange(BLOCK)[None, None, :]).reshape(reps, -1)
    return idx[:, :n]


def q5_95(v):
    v = v[np.isfinite(v)]
    if v.size == 0:
        return np.nan, np.nan
    return float(np.quantile(v, 0.05)), float(np.quantile(v, 0.95))


def segments(y, p, length):
    out = []
    for k in range(y.size // length):
        ys, ps = y[k * length : (k + 1) * length], p[k * length : (k + 1) * length]
        ev = int(ys.sum())
        out.append((ev, fast_ap(ys, ps) / ys.mean() if ev else np.nan))
    return out


def stats(y, p, alert, naive, idx, comp_boot, rng, extra_alerts):
    n = y.size
    base = float(y.mean())
    Yb, Pb = y[idx], p[idx]
    ap = fast_ap(y, p)
    ap_b = np.array([fast_ap(Yb[i], Pb[i]) for i in range(idx.shape[0])])
    base_b = Yb.mean(1)
    bss_b = 1 - ((Pb - Yb) ** 2).mean(1) / ((naive - Yb) ** 2).mean(1)
    citl_b = (Pb - Yb).mean(1)
    slope_b = slopes(Yb, Pb)
    A = alert[idx]
    na = A.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        prec_b = (Yb * A).sum(1) / na
    row = {
        "n": n,
        "events": int(y.sum()),
        "base": base,
        "pr_auc": ap,
        "lift": ap / base if base else np.nan,
        "bss_hat": 1 - np.mean((p - y) ** 2) / np.mean((naive - y) ** 2),
        "citl_hat": float(np.mean(p - y)),
        "slope_hat": float(slopes(y, p)[0]),
        "ece": ece_fast(y, p),
        "ece_null95_indep": float(
            np.quantile([ece_fast((rng.random(n) < p).astype(float), p) for _ in range(200)], 0.95)
        ),
        "alert_rate": float(alert.mean()),
        "precision": float(y[alert].mean()) if alert.any() else np.nan,
    }
    row["precdiff_hat"] = row["precision"] - base
    for name, v in (
        ("s1", ap_b - base_b),
        ("s2", ap_b - comp_boot),
        ("bss", bss_b),
        ("citl", citl_b),
        ("slope", slope_b),
        ("precdiff", prec_b - base_b),
    ):
        row[f"{name}_lo"], row[f"{name}_hi"] = q5_95(v)
    for name, al in extra_alerts.items():
        row[f"{name}_rate"] = float(al.mean())
        row[f"{name}_prec"] = float(y[al].mean()) if al.any() else np.nan
    for length in (252, 126):
        segs = segments(y, p, length)
        row[f"seg{length}_events"] = ";".join(str(e) for e, _ in segs)
        row[f"seg{length}_lift"] = ";".join(f"{v:.5f}" for _, v in segs)
    return row


# ----------------------------------------------------------------------------- replicate
def replicate(cond, setup, rep_seed, boot_reps=B, models_only=None, lengths=None, gate=True):
    rng = np.random.default_rng(rep_seed)
    rho, sigma, rate, a = cond["rho"], cond["sigma"], cond["rate"], setup["a"]
    z = latent(rng, TOTAL + 3, rho)
    u = rng.random(TOTAL + 3)
    mult = None
    if "mult" in cond:
        mult = np.ones(TOTAL + 3)
        mult[EVAL_START + EVAL // 2 :] = cond["mult"]
    y_all = labels_from(u, shock_prob(z, a, sigma, mult))
    zz = z[:TOTAL]
    pgrid = np.asarray(setup["pgrid"])
    noise = {k: rng.normal(size=TOTAL) for k in ("G_mid", "G_weak", "B_rank", "C", "W")}
    P = {
        "G_full": model_p(zz, 0.0, None, pgrid),
        "G_mid": model_p(zz, 0.5, noise["G_mid"], pgrid),
        "G_weak": model_p(zz, 1.0, noise["G_weak"], pgrid),
        "B_rank": model_p(zz, 2.0, noise["B_rank"], pgrid),
        "W_abs_0.03": model_p(zz, setup["s_w"]["W_abs_0.03"], noise["W"], pgrid),
        "W_rel_0.15": model_p(zz, setup["s_w"]["W_rel_0.15"], noise["W"], pgrid),
    }
    comp = model_p(zz, 0.5, noise["C"], pgrid)
    for k in ("B_over_1.3", "B_over_1.6", "B_under_0.75", "B_under_0.6"):
        P[k] = distort(P["G_mid"], k, rate)
    P["B_extreme_0.7"] = distort(P["G_mid"], "B_extreme_0.7", rate)
    P["B_flat_1.4"] = distort(P["G_mid"], "B_flat_1.4", rate)
    dev = slice(BURN, BURN + DEV)
    naive = float(y_all[dev].mean())
    P["B_none"] = np.full(TOTAL, naive)
    ev = slice(EVAL_START, EVAL_START + EVAL)
    y = y_all[ev]
    rows = []
    names = models_only or list(P)
    for length in lengths or LENGTHS:
        idx = boot_index(rng, length, boot_reps)
        ce = comp[ev][:length]
        comp_boot = np.array([fast_ap(y[:length][i], ce[i]) for i in idx])
        for name in names:
            p_all = P[name]
            thr_a = np.quantile(p_all[EVAL_START - GAP - 756 : EVAL_START - GAP], 0.85)
            win = np.lib.stride_tricks.sliding_window_view(
                p_all[EVAL_START - 252 : EVAL_START + EVAL - 1], 252
            )
            thr_b = np.quantile(win, 0.85, axis=1)
            pe = p_all[ev]
            extra = {"h3b": (pe >= thr_b)[:length], "h3c": (pe >= 0.20)[:length]}
            r = stats(
                y[:length], pe[:length], (pe >= thr_a)[:length], naive, idx, comp_boot, rng, extra
            )
            rows.append({"model": name, "mode": "fixed", "naive": naive, **r})
    if gate:
        cum = np.cumsum(y)
        k = next((c for c in CHECKPOINTS if cum[c - 1] >= 60), None)
        length = k or EVAL
        idx = boot_index(rng, length, boot_reps)
        ce = comp[ev][:length]
        comp_boot = np.array([fast_ap(y[:length][i], ce[i]) for i in idx])
        for name in names:
            p_all = P[name]
            thr_a = np.quantile(p_all[EVAL_START - GAP - 756 : EVAL_START - GAP], 0.85)
            pe = p_all[ev][:length]
            r = stats(y[:length], pe, pe >= thr_a, naive, idx, comp_boot, rng, {})
            rows.append(
                {"model": name, "mode": "gate", "gate_ok": int(k is not None), "naive": naive, **r}
            )
    return rows


def run_chunk(args):
    ci, chunk, cond, setup, reps = args
    out = []
    for j in range(reps):
        seed = [SEED, 10, ci, chunk, j]
        for r in replicate(cond, setup, seed, gate="mult" not in cond):
            out.append({"condition": cond["name"], "replicate": chunk * 1000 + j, **r})
    return out


def run_sim8(args):
    cond, setup, j = args
    out = []
    for reps, tag in ((2000, "B2000"), (200, "B200")):
        rows = replicate(cond, setup, [SEED, 80, j], reps, ["G_mid"], [504], gate=False)
        out += [{"condition": "center", "replicate": j, "boot": tag, **r} for r in rows]
    return out


def population(setup, cond, ci):
    """SIM-2: population metrics of every model on a 200,000-session series."""
    rng = np.random.default_rng([SEED, 4, ci])
    z = latent(rng, POP_N + 3, cond["rho"])
    u = rng.random(POP_N + 3)
    y = labels_from(u, shock_prob(z, setup["a"], cond["sigma"]))
    zz = z[:POP_N]
    pgrid = np.asarray(setup["pgrid"])
    out = {}
    base = float(y.mean())
    gm = model_p(zz, 0.5, rng.normal(size=POP_N), pgrid)
    models = {
        "G_full": model_p(zz, 0.0, None, pgrid),
        "G_mid": gm,
        "G_weak": model_p(zz, 1.0, rng.normal(size=POP_N), pgrid),
        "B_rank": model_p(zz, 2.0, rng.normal(size=POP_N), pgrid),
    }
    for k in (
        "B_over_1.3",
        "B_over_1.6",
        "B_under_0.75",
        "B_under_0.6",
        "B_extreme_0.7",
        "B_flat_1.4",
    ):
        models[k] = distort(gm, k, cond["rate"])
    for name, p in models.items():
        ap = fast_ap(y, p)
        out[name] = {
            "pr_auc": ap,
            "lift": ap / base,
            "bss_vs_base": 1 - np.mean((p - y) ** 2) / np.mean((base - y) ** 2),
            "citl": float(np.mean(p - y)),
            "slope": float(slopes(y[:50_000], p[:50_000])[0]),
            "ece_50k": ece_fast(y[:50_000], p[:50_000]),
        }
    out["base"] = base
    return out


def main():
    t0 = time.time()
    chk = np.random.default_rng(7)
    for n in (504, 1008, 507):
        p = chk.beta(2, 12, n)
        y = (chk.random(n) < p).astype(float)
        assert abs(ece_fast(y, p) - reliability(y, p)[1]) < 1e-12
        pr = np.round(p, 2)  # ties
        assert (
            abs(fast_ap(y, pr) - pr_auc(y, pr)) < 1e-12
            and abs(fast_ap(y, p) - pr_auc(y, p)) < 1e-12
        )
        i = boot_index(chk, n, 3)[0]
        assert abs(fast_ap(y[i], p[i]) - pr_auc(y[i], p[i])) < 1e-12

    conds = PLAN["process"]["stationary_conditions"]
    center = conds[0]
    setups = {}
    for c in conds:
        a = calibrate_a(c["rho"], c["sigma"], c["rate"])
        setups[c["name"]] = {"a": a, "pgrid": event_prob_grid(c["rho"], c["sigma"], a).tolist()}
    s_w = solve_margin_s(
        np.asarray(setups["center"]["pgrid"]), setups["center"]["a"], center["rho"], center["sigma"]
    )
    for s in setups.values():
        s["s_w"] = {"W_abs_0.03": s_w["W_abs_0.03"], "W_rel_0.15": s_w["W_rel_0.15"]}
    drift = []
    for d in PLAN["process"]["drift_conditions_reported_only"]:
        drift.append(
            {**center, "name": d["name"], "mult": d["evaluation_second_half_q_multiplier"]}
        )
        setups[d["name"]] = setups["center"]
    pop = {c["name"]: population(setups[c["name"]], c, ci) for ci, c in enumerate(conds)}
    setup_out = {
        "plan_id": PLAN["plan_id"],
        "a": {k: v["a"] for k, v in setups.items()},
        "margin_models": s_w,
        "population_metrics": pop,
    }
    (HERE / "sim_setup.json").write_text(json.dumps(setup_out, indent=1, default=float) + "\n")
    print("setup done", round(time.time() - t0), "s", flush=True)

    tasks = []
    for ci, c in enumerate(conds + drift):
        for chunk in range(REPS // 25):
            tasks.append((ci, chunk, c, setups[c["name"]], 25))
    with Pool(4) as pool:
        rows = [r for part in pool.imap_unordered(run_chunk, tasks) for r in part]
        print("main done", round(time.time() - t0), "s", flush=True)
        s8 = [
            r
            for part in pool.map(run_sim8, [(center, setups["center"], j) for j in range(300)])
            for r in part
        ]
    for name, data in (("sim_stats.jsonl.gz", rows), ("sim8_stats.jsonl.gz", s8)):
        with gzip.open(HERE / name, "wt", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, default=float) + "\n")
    print("all done", round(time.time() - t0), "s", len(rows), len(s8), flush=True)


if __name__ == "__main__":
    main()
