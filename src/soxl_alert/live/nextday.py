"""Next-session large-move frequencies by volatility quintile (decision record 24-2).

Descriptive statistics, not a model. Target: Phase 5 T8 = close_fixed, 1, any (|close_{t+1} /
close_t - 1| >= 5%), unchanged. Volatility rank: ``rv_20_rank_252`` = the share of the last 252
values of rv_20 (std of 20 log returns x sqrt(252)) that are <= today's, the rank Phase 6 uses for
its volatility-rank baselines (``alerting/rates.VOL_RANK``). Quintile edges and frequencies come
from the development period only (2010..2023, after the 130-session warm-up, label end before
2024-01-02). ``compute`` runs once on the development store; the table is committed and its
SHA-256 is pinned here; the briefing only loads and checks it.

``recent`` (decision record 26) adds the same frequencies on the live bars of the last 756 sessions
whose next-session result is known, with the table's fixed edges: a descriptive statistic on live
data (``guard.allow_descriptive``), never used for a stage, threshold or model.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.live import guard

TABLE = Path("models/live/next_day_table.json")
TABLE_SHA256 = "41ab832ec06d453217cca6e0af010bbaa6517dc9f3dfbd04e56242487bc9c979"
VOL_RANK = "rv_20_rank_252"
T8 = ("close_fixed", 1, "any")
NOTE = (
    "다음 날 방향을 맞히는 근거는 없다(Phase 5 T1 기각, 방향 AUC 0.505). "
    "상승·하락 비율은 과거 빈도일 뿐 예측이 아니다."
)


HISTORY_PERIOD = {"start_year": 2010, "end_year": 2023}  # the fixed table's development period
RECENT_SESSIONS = 756  # about three years
MIN_RECENT_ROWS = 30  # fewer rows in today's quintile -> "표본 부족"
RECENT_NOTE = (
    "최근 3년 빈도는 운영 데이터의 최근 756거래일(다음 날 결과가 확정된 행) 가운데 오늘과 같은 "
    "분위(고정 경계)의 서술 통계다. 경보 단계·임계값·모델에 쓰지 않는다."
)


class TableMismatch(RuntimeError):
    pass


def _rows(ds):
    """(rank, y, up, down, next-day return) of rows with a known T8 label."""
    from soxl_alert.optimize.targets import Target, target_rows

    rows = target_rows(ds, Target("T8", *T8))
    base = f"{T8[0]}__h{T8[1]}"
    up = ds.labels[f"{base}__up"].loc[rows.index].to_numpy(dtype=float)
    down = ds.labels[f"{base}__down"].loc[rows.index].to_numpy(dtype=float)
    vr = ds.features[VOL_RANK].loc[rows.index].to_numpy(dtype=float)
    ok = ~np.isnan(vr)
    return rows.index[ok], vr[ok], rows.y[ok], up[ok], down[ok]


def quintile(v: float, edges: list[float]) -> int:
    """1..5: Q1 = v <= e1, ..., Q5 = v > e4."""
    return int(np.searchsorted(np.asarray(edges), v, side="left")) + 1


def frequencies(vr, y, up, down, edges) -> list[dict]:
    q = np.array([quintile(v, edges) for v in vr])
    out = []
    for k in range(1, 6):
        m = q == k
        n = int(m.sum())
        out.append(
            {
                "quintile": k,
                "rows": n,
                "event_rate": float(y[m].mean()) if n else None,
                "up_rate": float(up[m].mean()) if n else None,
                "down_rate": float(down[m].mean()) if n else None,
            }
        )
    return out


def compute(root: Path, cfg: dict) -> Path:
    """One-time: development store only (sealed load; nothing from 2024-01-02 on)."""
    from soxl_alert.features.dataset import build_dataset

    sealed = copy.deepcopy(cfg)
    sealed["research"]["oos_evaluated"] = False
    ds = build_dataset(sealed, root)
    idx, vr, y, up, down = _rows(ds)
    if idx.max() >= pd.Timestamp("2024-01-02"):
        raise AssertionError("rows reach 2024")
    edges = [float(e) for e in np.quantile(vr, [0.2, 0.4, 0.6, 0.8])]
    out = {
        "target": "T8 = close_fixed, 1, any: |close(t+1)/close(t) - 1| >= 5% (Phase 5, unchanged)",
        "rank": f"{VOL_RANK}: share of the last 252 rv_20 values <= today's (Phase 6 volatility "
        "rank); rv_20 = std of 20 daily log returns x sqrt(252)",
        "period": {"first": str(idx.min().date()), "last": str(idx.max().date()), "rows": len(idx)},
        "quintile_rule": "Q1: rank <= e1, Q2: e1 < rank <= e2, ..., Q5: rank > e4",
        "edges": edges,
        "overall": {
            "event_rate": float(y.mean()),
            "up_rate": float(up.mean()),
            "down_rate": float(down.mean()),
        },
        "table": frequencies(vr, y, up, down, edges),
        "note": NOTE,
    }
    path = Path(root) / TABLE
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def reference_2024(root: Path, cfg: dict, table: dict) -> list[dict]:
    """Report only: the same frequencies on 2024-01-02..2026-11-03 with the fixed edges."""
    import datetime as dt

    from soxl_alert.features.dataset import build_dataset

    unsealed = copy.deepcopy(cfg)
    unsealed["research"]["oos_evaluated"] = True  # dev store < 2024-01-02, OOS store from then
    cap = pd.Timestamp(dt.date(2026, 11, 3))
    ds = build_dataset(unsealed, root, last_bar=cap.date())
    base = f"{T8[0]}__h{T8[1]}"
    lab = ds.labels
    up, down = lab[f"{base}__up"], lab[f"{base}__down"]
    y = pd.concat([up, down], axis=1).max(axis=1, skipna=False)
    t1 = pd.to_datetime(lab[f"{base}__t1"])
    vr = ds.features[VOL_RANK]
    pos = np.arange(len(ds.features.index))
    keep = (
        (pos >= int(cfg["indicators"]["warmup_sessions"]))
        & y.notna().to_numpy()
        & (t1 <= cap).to_numpy()
        & vr.notna().to_numpy()
        & (ds.features.index >= pd.Timestamp("2024-01-02"))
    )
    return frequencies(
        vr[keep].to_numpy(),
        y[keep].to_numpy(),
        up[keep].to_numpy(),
        down[keep].to_numpy(),
        table["edges"],
    )


def load(root: Path) -> dict:
    raw = (Path(root) / TABLE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_SHA256:
        raise TableMismatch("models/live/next_day_table.json does not match its pinned SHA-256")
    return json.loads(raw)


def today(table: dict, rank: float) -> dict:
    q = quintile(rank, table["edges"])
    row = table["table"][q - 1]
    return {
        "vol_rank": round(float(rank), 4),
        "quintile": q,
        "event_rate_pct": round(100 * row["event_rate"]),
        "up_rate_pct": round(100 * row["up_rate"]),
        "down_rate_pct": round(100 * row["down_rate"]),
        "rows": row["rows"],
        "period": f"{table['period']['first']}..{table['period']['last']}",
    }


def recent(soxl: pd.DataFrame, ranks: pd.Series, scenarios, as_of, edges, warmup: int) -> dict:
    """Recent next-session frequencies in today's quintile (descriptive, decision record 26).

    Rows: the last ``RECENT_SESSIONS`` bars before ``as_of`` whose T8 label is known (the next
    close exists), whose volatility rank exists and that lie after the first ``warmup`` bars of
    the fetched history. Quintiles use the table's fixed ``edges``.
    """
    guard.allow_descriptive("recent_next_day_frequency", soxl)
    from soxl_alert.labels.events import all_labels

    as_ts = pd.Timestamp(as_of)
    s = soxl.loc[soxl.index <= as_ts]
    sc = [x for x in scenarios if x.name == T8[0]]
    lab = all_labels(s[["open", "high", "low", "close"]], sc, [T8[1]])
    base = f"{T8[0]}__h{T8[1]}"
    up, down = lab[f"{base}__up"], lab[f"{base}__down"]
    y = pd.concat([up, down], axis=1).max(axis=1, skipna=False)
    r = ranks.reindex(s.index)
    keep = (
        (np.arange(len(s)) >= warmup)
        & y.notna().to_numpy()
        & r.notna().to_numpy()
        & (s.index < as_ts)
    )
    idx = s.index[keep][-RECENT_SESSIONS:]
    if as_ts not in r.index or pd.isna(r.loc[as_ts]):
        raise ValueError("no volatility rank today")
    q = quintile(float(r.loc[as_ts]), edges)
    qs = np.array([quintile(v, edges) for v in r.loc[idx].to_numpy()])
    m = qs == q
    n = int(m.sum())

    def pct(x):
        return round(100 * float(x[m].mean())) if n else None

    return {
        "quintile": q,
        "rows": n,
        "insufficient": n < MIN_RECENT_ROWS,
        "event_rate_pct": pct(y.loc[idx].to_numpy()),
        "up_rate_pct": pct(up.loc[idx].to_numpy()),
        "down_rate_pct": pct(down.loc[idx].to_numpy()),
        "window_rows": len(idx),
        "window_complete": len(idx) == RECENT_SESSIONS,
        "window_first": str(idx[0].date()) if len(idx) else None,
        "window_last": str(idx[-1].date()) if len(idx) else None,
        "window_sessions": RECENT_SESSIONS,
        "min_rows": MIN_RECENT_ROWS,
        "edges": "next_day_table.json (fixed, 2010..2023)",
        "role": "descriptive",
    }
