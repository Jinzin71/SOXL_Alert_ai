"""T7 stage and alert rate by volatility quintile (decision record 35 addendum 3): a descriptive
statistic for the report only. Nothing here changes a threshold, the model, a stage or the table.

Every development row of 2010..2023 is scored with the exported frozen parameters
(``models/live/T7-...params.json``, no fit) and the alert engine's own abstain rules (missing
features; more than ``phase6.abstain.max_out_of_support`` features outside the card's support).
Rows are split by ``rv_20_rank_252`` with the next-day table's fixed quintile edges. The same table
for 2024-01-02 onwards is a reference only. 2010..2023 is T7's training period, so those figures
are in-sample.

    python -m soxl_alert.reports.t7_vol_quintiles      # writes reports/t7_vol_quintiles.json
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import tiers as TI
from soxl_alert.live import nextday
from soxl_alert.live.params import CARD, FrozenT7

OUT = Path("reports/t7_vol_quintiles.json")
VOL_RANK = "rv_20_rank_252"
OOS_START = pd.Timestamp("2024-01-02")


def stages(feats: pd.DataFrame, card: dict, model, max_outside: int) -> pd.Series:
    """Each row's T7 stage code (tiers.ABSTAIN..HIGH_ALERT), as ``engine.score_features``."""
    cols = card["features"]
    x = feats[cols]
    missing = x.isna().any(axis=1).to_numpy()
    lo = np.array([card["support"][c][0] for c in cols])
    hi = np.array([card["support"][c][1] for c in cols])
    v = x.to_numpy(dtype=float)
    outside = ((v < lo) | (v > hi)).sum(axis=1)
    raw = model.predict_proba(feats)
    tier = TI.assign(raw, card["thresholds"]["model"])
    tier[missing | (outside > max_outside)] = TI.ABSTAIN
    return pd.Series(tier, index=feats.index)


def table(rank: np.ndarray, y: np.ndarray, stage: np.ndarray, edges: list[float]) -> list[dict]:
    """Per quintile: rows, abstained, base rate, alert rate (WARNING or above, of scored rows),
    precision (events among alert days), recall (alert days among events), HIGH ALERT days."""
    q = np.array([nextday.quintile(v, edges) for v in rank])
    out = []
    for k in [*range(1, 6), None]:
        m = np.ones(len(q), bool) if k is None else q == k
        scored = m & (stage != TI.ABSTAIN)
        alert = scored & (stage >= TI.WARNING)
        ev = scored & (y == 1)
        n, na, ne = int(scored.sum()), int(alert.sum()), int(ev.sum())
        out.append(
            {
                "quintile": "all" if k is None else k,
                "rows": int(m.sum()),
                "abstain": int((m & (stage == TI.ABSTAIN)).sum()),
                "scored": n,
                "events": ne,
                "base_rate": ne / n if n else None,
                "alert_days": na,
                "alert_rate": na / n if n else None,
                "hits": int((alert & (y == 1)).sum()),
                "precision": int((alert & (y == 1)).sum()) / na if na else None,
                "recall": int((alert & (y == 1)).sum()) / ne if ne else None,
                "high_alert_days": int((scored & (stage == TI.HIGH_ALERT)).sum()),
                "watch_days": int((scored & (stage == TI.WATCH)).sum()),
            }
        )
    return out


def _rows(ds, cfg: dict, card: dict, first, last) -> tuple[pd.Index, np.ndarray, np.ndarray]:
    """(dates, rank, y) of rows in [first, last] with a known T7 label and a volatility rank."""
    t = card["target"]["key"].rsplit("__", 1)[0]  # barrier_vol__h3
    lab = ds.labels
    up, down = lab[f"{t}__up"], lab[f"{t}__down"]
    y = pd.concat([up, down], axis=1).max(axis=1, skipna=False)
    vr = ds.features[VOL_RANK]
    idx = ds.features.index
    pos = np.arange(len(idx))
    keep = (
        (pos >= int(cfg["indicators"]["warmup_sessions"]))
        & y.notna().to_numpy()
        & vr.notna().to_numpy()
        & (idx >= pd.Timestamp(first))
        & (idx <= pd.Timestamp(last))
    )
    return idx[keep], vr[keep].to_numpy(dtype=float), y[keep].to_numpy(dtype=float)


def _period(ds, cfg, card, model, edges, first, last, label) -> dict:
    dates, rank, y = _rows(ds, cfg, card, first, last)
    st = stages(ds.features.loc[dates], card, model, cfg["phase6"]["abstain"]["max_out_of_support"])
    return {
        "label": label,
        "first": str(dates.min().date()),
        "last": str(dates.max().date()),
        "table": table(rank, y, st.to_numpy(), edges),
    }


def compute(root: Path, cfg: dict) -> dict:
    from soxl_alert.features.dataset import build_dataset

    root = Path(root)
    card = json.loads((root / CARD).read_text(encoding="utf-8"))
    model = FrozenT7.load(root)
    edges = nextday.load(root)["edges"]
    sealed = copy.deepcopy(cfg)
    sealed["research"]["oos_evaluated"] = False  # development rows only (< 2024-01-02)
    dev = build_dataset(sealed, root)
    if dev.features.index.max() >= OOS_START:
        raise AssertionError("the development load reaches 2024")
    out = {
        "note": "Descriptive only (decision record 35 addendum 3): no threshold, model, stage or "
        "table is changed from this. 2010..2023 is T7's training period (in-sample).",
        "model_id": card["model_id"],
        "label": card["target"]["label"],
        "alert": "stage WARNING or HIGH ALERT (engine: tier >= WARNING)",
        "rank": f"{VOL_RANK}, next-day table edges {edges} (Q1: rank <= e1, ..., Q5: rank > e4)",
        "periods": [
            _period(dev, cfg, card, model, edges, "2010-01-01", "2023-12-31", "development"),
        ],
    }
    unsealed = copy.deepcopy(cfg)
    unsealed["research"]["oos_evaluated"] = True  # dev store < 2024-01-02, OOS store from then
    ds = build_dataset(unsealed, root)
    out["periods"].append(
        _period(ds, cfg, card, model, edges, "2024-01-02", "2100-01-01", "reference (2024~)")
    )
    return out


def main() -> None:
    from soxl_alert.config import load_config

    root = Path.cwd()
    res = compute(root, load_config())
    (root / OUT).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(root / OUT)


if __name__ == "__main__":
    main()
