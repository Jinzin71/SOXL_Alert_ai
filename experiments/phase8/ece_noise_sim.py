"""Phase 8 design aid: noise floor of the project's ECE (10 quantile bins) for a PERFECTLY
calibrated predictor. SYNTHETIC DATA ONLY: no market data, no development rows, no OOS rows,
no model. Used to size the new study's calibration criterion, never to reinterpret T7.

Run: .venv/bin/python experiments/phase8/ece_noise_sim.py
"""

import json

import numpy as np

from soxl_alert.validation.metrics import reliability

SEED = 20261106


def iid(rng, n, mean=0.13, sd=0.08):
    """Independent rows: p ~ Beta(mean, sd), y ~ Bernoulli(p)."""
    k = mean * (1 - mean) / sd**2 - 1
    p = rng.beta(mean * k, (1 - mean) * k, n)
    return rng.random(n) < p, p


def clustered(rng, n, rho=0.97):
    """Overlapping 3-session labels on a persistent daily shock probability (volatility
    clustering): y_t = any shock in t+1..t+3, p_t = exact probability of that event."""
    m = n + 3
    z = np.empty(m)
    z[0] = rng.normal()
    e = rng.normal(size=m) * np.sqrt(1 - rho**2)
    for i in range(1, m):
        z[i] = rho * z[i - 1] + e[i]
    q = np.clip(0.046 * np.exp(0.6 * z - 0.18), 0, 0.5)
    s = rng.random(m) < q
    y = np.array([s[t + 1 : t + 4].any() for t in range(n)])
    p = np.array([1 - np.prod(1 - q[t + 1 : t + 4]) for t in range(n)])
    return y, p


def summary(gen, n, reps, rng):
    eces, rates = [], []
    for _ in range(reps):
        y, p = gen(rng, n)
        eces.append(reliability(y, p)[1])
        rates.append(float(np.mean(y)))
    e = np.array(eces)
    return {
        "n": n,
        "mean_event_rate": round(float(np.mean(rates)), 3),
        "ece_median": round(float(np.median(e)), 4),
        "ece_p90": round(float(np.quantile(e, 0.9)), 4),
        "ece_p95": round(float(np.quantile(e, 0.95)), 4),
        "share_ece_above_0.05": round(float((e > 0.05).mean()), 3),
    }


def main():
    rng = np.random.default_rng(SEED)
    out = {"seed": SEED, "iid": [], "clustered_rho_0.97": []}
    for n in (250, 504, 710, 1000, 1500):
        out["iid"].append(summary(iid, n, 2000, rng))
        out["clustered_rho_0.97"].append(summary(clustered, n, 1000, rng))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
