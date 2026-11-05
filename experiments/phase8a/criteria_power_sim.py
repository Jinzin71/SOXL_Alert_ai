"""Phase 8A design aid: how the DRAFT criteria S1-S7 behave on SYNTHETIC data.

SYNTHETIC ONLY: no market data, no development or OOS rows, no model is trained. Predictors are
written down from the simulated process itself (an oracle and fixed distortions of it). Used to
review the draft criteria; never to reinterpret T7.

Process: persistent daily shock probability (AR(1) latent, rho 0.97); label y_t = any shock in
t+1..t+3 (overlapping 3-session labels). Oracle p_t = exact probability of that event.

Run: .venv/bin/python experiments/phase8a/criteria_power_sim.py
"""

import json
from multiprocessing import Pool

import numpy as np

from soxl_alert.validation.metrics import pr_auc, reliability

SEED = 20261107
BLOCK, B, R = 20, 300, 200  # reduced bootstrap reps for a design check (draft says 2,000)
DELTA, CITL_BAND, SLOPE_BAND = 0.03, 0.03, (0.8, 1.25)


def process(rng, n, rho=0.97):
    m = n + 3
    z = np.empty(m)
    z[0] = rng.normal()
    e = rng.normal(size=m) * np.sqrt(1 - rho**2)
    for i in range(1, m):
        z[i] = rho * z[i - 1] + e[i]
    q = np.clip(0.046 * np.exp(0.6 * z - 0.18), 0, 0.5)
    s = rng.random(m) < q
    y = np.array([s[t + 1 : t + 4].any() for t in range(n)]).astype(int)
    p = np.array([1 - np.prod(1 - q[t + 1 : t + 4]) for t in range(n)])
    return y, p


def ece_fast(y, p, bins=10):
    """Same value as validation.metrics.reliability (10 equal-count bins); checked in main()."""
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


def distort(p, kind, rng):
    if kind == "calibrated":
        return p
    if kind == "level_high":  # every probability 1.5x in odds
        return expit(logit(p) + np.log(1.5))
    if kind == "too_extreme":  # logit spread 1/0.75 too wide
        return expit(np.log(0.13 / 0.87) + (logit(p) - np.log(0.13 / 0.87)) / 0.75)
    if kind == "noisy_weaker":  # same calibration on average, less ranking power
        return expit(logit(p) + rng.normal(0, 0.6, p.size))
    raise ValueError(kind)


def slope(y, p):
    """Calibration slope/intercept: logistic regression of y on logit(p) (Newton)."""
    x = logit(p)
    X = np.column_stack([np.ones_like(x), x])
    w = np.array([0.0, 1.0])
    for _ in range(25):
        mu = expit(X @ w)
        g = X.T @ (y - mu)
        h = X.T @ (X * (mu * (1 - mu))[:, None])
        try:
            step = np.linalg.solve(h, g)
        except np.linalg.LinAlgError:
            return np.nan
        w = w + step
        if np.abs(step).max() < 1e-8:
            break
    return w[1]


def blocks(rng, n):
    starts = rng.integers(0, n - BLOCK + 1, size=int(np.ceil(n / BLOCK)))
    return np.concatenate([np.arange(s, s + BLOCK) for s in starts])[:n]


def evaluate(rng, y, p, comp, naive, thr, seg_len, seg_min):
    base = y.mean()
    alert = p >= thr
    stats = {k: [] for k in ("s1", "s2", "bss", "citl", "slope", "prec")}
    for _ in range(B):
        i = blocks(rng, y.size)
        yb, pb, cb, ab = y[i], p[i], comp[i], alert[i]
        if yb.sum() == 0:
            continue
        stats["s1"].append(pr_auc(yb, pb) - yb.mean())
        stats["s2"].append(pr_auc(yb, pb) - pr_auc(yb, cb))
        stats["bss"].append(1 - np.mean((pb - yb) ** 2) / np.mean((naive - yb) ** 2))
        stats["citl"].append(pb.mean() - yb.mean())
        stats["slope"].append(slope(yb, pb))
        stats["prec"].append(yb[ab].mean() if ab.any() else np.nan)
    q = {k: np.nanquantile(v, [0.05, 0.95]) for k, v in stats.items()}
    ece = ece_fast(y, p)
    null = [ece_fast((rng.random(p.size) < p).astype(float), p) for _ in range(300)]
    b_hat = slope(y, p)
    prec = y[alert].mean() if alert.any() else np.nan
    rate = alert.mean()
    segs = []
    for k in range(y.size // seg_len):
        ys, ps = y[k * seg_len : (k + 1) * seg_len], p[k * seg_len : (k + 1) * seg_len]
        segs.append(
            "INSUFFICIENT"
            if ys.sum() < seg_min
            else ("PASS" if pr_auc(ys, ps) / ys.mean() > 1 else "FAIL")
        )
    s7 = "FAIL" if "FAIL" in segs else ("INSUFFICIENT" if "INSUFFICIENT" in segs else "PASS")
    c = {
        "S1": q["s1"][0] > 0,
        "S2": q["s2"][0] > -DELTA,
        "S3": q["bss"][0] > 0,
        "S4a": -CITL_BAND <= q["citl"][0] and q["citl"][1] <= CITL_BAND,
        "S4b": SLOPE_BAND[0] <= b_hat <= SLOPE_BAND[1] and q["slope"][0] <= 1 <= q["slope"][1],
        "S4c_fixed": ece <= 0.05,
        "S4c_noise": ece <= np.quantile(null, 0.95),
        "S5": (not np.isnan(prec)) and prec >= 1.5 * base and q["prec"][0] > base,
        "S6": 0.10 <= rate <= 0.20,
    }
    out = {k: "PASS" if v else "FAIL" for k, v in c.items()}
    out["S7"] = s7
    out["_events"] = int(y.sum())
    out["_seg_insufficient_share"] = (
        float(np.mean([s == "INSUFFICIENT" for s in segs])) if segs else 1.0
    )
    return out


def verdict(c, ece_key):
    keys = ["S1", "S2", "S3", "S4a", "S4b", ece_key, "S5", "S6", "S7"]
    v = [c[k] for k in keys]
    if c["_events"] < 60:
        return "INCONCLUSIVE"
    if "FAIL" in v:
        return "FAIL"
    if "INSUFFICIENT" in v:
        return "INCONCLUSIVE"
    return "PASS"


CONFIGS = [
    (kind, n, seg)
    for kind in ("calibrated", "level_high", "too_extreme", "noisy_weaker")
    for n, seg in ((504, 126), (504, 252), (1008, 126), (1008, 252))
]


def run_config(idx):
    kind, n, seg_len = CONFIGS[idx]
    rng = np.random.default_rng([SEED, idx])
    y_dev, p_dev = process(
        np.random.default_rng(SEED), 3000
    )  # same synthetic development stretch for all
    naive = y_dev.mean()
    thr = float(
        np.quantile(distort(p_dev, kind, rng), 0.85)
    )  # H3a-style threshold, synthetic development scores
    rows = []
    for _ in range(R):
        y, p = process(rng, n)
        pm = distort(p, kind, rng)
        comp = distort(p, "noisy_weaker", rng)  # comparator weaker than the oracle
        rows.append(evaluate(rng, y, pm, comp, naive, thr, seg_len, 20))
    keys = ["S1", "S2", "S3", "S4a", "S4b", "S4c_fixed", "S4c_noise", "S5", "S6", "S7"]
    summ = {k: round(float(np.mean([r[k] == "PASS" for r in rows])), 3) for k in keys}
    summ["S7_insufficient"] = round(float(np.mean([r["S7"] == "INSUFFICIENT" for r in rows])), 3)
    for ece_key in ("S4c_fixed", "S4c_noise"):
        v = [verdict(r, ece_key) for r in rows]
        summ[f"verdict_{ece_key}"] = {
            x: round(v.count(x) / len(v), 3) for x in ("PASS", "FAIL", "INCONCLUSIVE")
        }
    summ["mean_events"] = round(float(np.mean([r["_events"] for r in rows])), 1)
    summ["events_ge_60"] = round(float(np.mean([r["_events"] >= 60 for r in rows])), 3)
    return {
        "model": kind,
        "n": n,
        "segment": seg_len,
        "naive_rate": round(float(naive), 4),
        "result": summ,
    }


def main():
    chk = np.random.default_rng(1)
    for n in (504, 1008, 507):
        p = chk.beta(2, 12, n)
        y = (chk.random(n) < p).astype(float)
        assert abs(ece_fast(y, p) - reliability(y, p)[1]) < 1e-12
    with Pool(4) as pool:
        runs = pool.map(run_config, range(len(CONFIGS)))
    for r in runs:
        print(r["model"], r["n"], r["segment"], json.dumps(r["result"]))
    out = {"seed": SEED, "bootstrap_reps": B, "replicates": R, "block": BLOCK, "runs": runs}
    with open("experiments/phase8a/criteria_power_sim_output.json", "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
