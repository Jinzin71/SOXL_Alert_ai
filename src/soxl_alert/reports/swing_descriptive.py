"""Swing conditions, descriptive statistics (decision record 37): report only.

C1-C3 and their count are computed on every SOXL development row of 2010..2023 after the 130-session
warm-up (sealed load: no row from 2024-01-02 on is read). For each count 0..3, each condition alone
and all days: rows, and the 5/10/20-session forward close return's mean, median and up share. A
thinned table (inside one group, from the front, only days at least h sessions after the last kept
day) shows how much overlapping signals inflate the counts. A non-circular moving-block bootstrap
(block 20, 2,000 draws, seed 20261201) gives a 90% interval for "group mean - all-days mean". The
same tables for 2024-01-02 onwards are a reference. Nothing here changes a condition, a threshold
or any operational decision.

    python -m soxl_alert.reports.swing_descriptive   # writes reports/swing_conditions_descriptive.json
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.features.swing import CONDITIONS, build_swing_features, forward_returns

OUT = Path("reports/swing_conditions_descriptive.json")
HORIZONS = (5, 10, 20)
BLOCK, REPS, SEED, LEVEL = 20, 2000, 20261201, 0.90
OOS_START = pd.Timestamp("2024-01-02")


def rows(ohlcv: pd.DataFrame, chart: dict | None, warmup: int) -> pd.DataFrame:
    """Conditions, count and forward returns of every row after the warm-up."""
    f, _ = build_swing_features(ohlcv, chart)
    out = pd.concat([f[[*CONDITIONS, "swing_count"]], forward_returns(ohlcv["close"])], axis=1)
    return out.iloc[warmup:].dropna(subset=["swing_count"])


def describe(r: np.ndarray) -> dict:
    r = r[~np.isnan(r)]
    if not len(r):
        return {"n": 0, "mean": None, "median": None, "up_share": None}
    return {
        "n": int(len(r)),
        "mean": round(float(r.mean()), 5),
        "median": round(float(np.median(r)), 5),
        "up_share": round(float((r > 0).mean()), 4),
    }


def thin(mask: np.ndarray, h: int) -> np.ndarray:
    """Positions of ``mask`` kept from the front, each at least ``h`` rows after the last kept."""
    kept, last = [], -(10**9)
    for i in np.flatnonzero(mask):
        if i - last >= h:
            kept.append(i)
            last = i
    return np.array(kept, int)


def block_indices(n: int, block: int, reps: int, rng: np.random.Generator) -> np.ndarray:
    """Row indices of ``reps`` non-circular moving-block resamples of length n."""
    k = -(-n // block)
    starts = rng.integers(0, n - block + 1, size=(reps, k))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(reps, -1)
    return idx[:, :n]


def diff_ci(mask: np.ndarray, r: np.ndarray, idx: np.ndarray) -> dict:
    """Point and 90% interval of mean(r | mask) - mean(r) over the resamples ``idx``."""
    point = float(r[mask].mean() - r.mean()) if mask.any() else None
    m, v = mask[idx], r[idx]
    cnt = m.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (v * m).sum(axis=1) / cnt - v.mean(axis=1)
    d = d[cnt > 0]
    a = (1 - LEVEL) / 2
    if point is None or not len(d):
        return {"diff": None, "lo": None, "hi": None}
    return {
        "diff": round(point, 5),
        "lo": round(float(np.quantile(d, a)), 5),
        "hi": round(float(np.quantile(d, 1 - a)), 5),
        "zero_inside": bool(np.quantile(d, a) <= 0 <= np.quantile(d, 1 - a)),
    }


def groups(df: pd.DataFrame) -> dict[str, np.ndarray]:
    g = {f"count_{k}": (df["swing_count"] == k).to_numpy() for k in range(4)}
    g |= {c: (df[c] == 1).to_numpy() for c in CONDITIONS}
    g["all"] = np.ones(len(df), bool)
    return g


def period(df: pd.DataFrame, label: str, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    gs = groups(df)
    out = {
        "label": label,
        "first": str(df.index.min().date()),
        "last": str(df.index.max().date()),
        "rows": {k: int(m.sum()) for k, m in gs.items()},
        "horizons": {},
    }
    for h in HORIZONS:
        col = df[f"ret_{h}"].to_numpy(dtype=float)
        ok = ~np.isnan(col)
        r = col[ok]
        idx = block_indices(len(r), BLOCK, REPS, rng)
        cell = {}
        for k, m in gs.items():
            mm = m[ok]
            kept = thin(mm, h)
            cell[k] = {
                "all_days": describe(r[mm]),
                "thinned": describe(r[kept]) if len(kept) else describe(np.array([])),
                "vs_all": None if k == "all" else diff_ci(mm, r, idx),
            }
        out["horizons"][f"h{h}"] = cell
    return out


def compute(root: Path, cfg: dict) -> dict:
    from soxl_alert.data.loader import load_source

    root = Path(root)
    manifest = root / cfg["data"]["manifest"]
    primary = cfg["features"]["primary"]
    chart = cfg["indicators"]["chart"]
    warm = int(cfg["indicators"]["warmup_sessions"])
    sealed = copy.deepcopy(cfg)
    sealed["research"]["oos_evaluated"] = False  # development rows only (< 2024-01-02)
    dev = load_source(manifest, primary, root, cfg=sealed).frame
    if dev.index.max() >= OOS_START:
        raise AssertionError("the development load reaches 2024")
    d = rows(dev, chart, warm)
    d = d[(d.index >= "2010-01-01") & (d.index <= "2023-12-31")]
    unsealed = copy.deepcopy(cfg)
    unsealed["research"]["oos_evaluated"] = True  # dev store < 2024-01-02, OOS store from then
    full = load_source(manifest, primary, root, cfg=unsealed).frame
    ref = rows(full, chart, warm)
    ref = ref[ref.index >= OOS_START]
    return {
        "note": "Descriptive only (decision record 37): no condition, threshold, stage, model or "
        "operational decision is changed from this. Returns are adjusted-close C(t+h)/C(t) - 1.",
        "conditions": {
            "swing_c1": "Bollinger(20, 2.0) lower-band return within 3 sessions, close >= lower",
            "swing_c2": "RSI crossed above Signal from RSI <= 30 within 3 sessions",
            "swing_c3": "%K crossed above %D from %K <= 20 within 3 sessions",
        },
        "bootstrap": {
            "kind": "non-circular moving block",
            "block": BLOCK,
            "reps": REPS,
            "seed": SEED,
            "level": LEVEL,
            "statistic": "mean(group) - mean(all days)",
        },
        "thinning": "inside one group, from the front, keep a day only if it is at least h "
        "sessions after the last kept day",
        "periods": [
            period(d, "development 2010-2023"),
            period(ref, "reference 2024~"),
        ],
    }


def main() -> None:
    from soxl_alert.config import load_config

    root = Path.cwd()
    res = compute(root, load_config())
    (root / OUT).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(root / OUT)


if __name__ == "__main__":
    main()
