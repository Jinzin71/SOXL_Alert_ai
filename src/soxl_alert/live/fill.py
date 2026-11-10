"""Filling an expected-session daily row that Yahoo returned with empty prices (decision record 30
addition).

On 2026-11-10 the daily chart returned the 2026-11-09 row of SOXL, SOXX, QQQ and SPY with null
open/high/low/close (the timestamp was there; ``parse_chart`` dropped the row). Only for such a
null row on the expected session, in this fixed order, from the same public chart API with the
same honest User-Agent:

1. ``range_5d``: the same symbol with ``range=5d&interval=1d``; its row for that date is used if
   it is complete.
2. ``intraday_rebuild``: that date's regular-session 5-minute bars (09:30-16:00 ET,
   ``includePrePost=false``) folded into one daily bar (open = first open, high = max, low = min,
   close = last close, volume = sum), used only when the response's ``regularMarketTime`` is that
   date, the rebuilt close is within 0.1% of ``meta.regularMarketPrice`` and no dividend or split
   falls on that date. The adjustment factor is the previous complete row's adjusted / raw close.
3. Otherwise nothing is filled (the caller refetches and, failing that, writes ``no_data``).

Yahoo's chart API has no official documentation; 5-minute bars are a commonly accepted intraday
interval of the same endpoint the daily request uses.
"""

from __future__ import annotations

import datetime as dt
import json
import time
import urllib.parse
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
PRICE_TOLERANCE = 0.001  # rebuilt close vs meta.regularMarketPrice
INTRADAY_INTERVAL = "5m"
OPEN_ET, CLOSE_ET = dt.time(9, 30), dt.time(16, 0)
OHLC = ("open", "high", "low", "close")


def _result(payload: bytes) -> dict:
    return json.loads(payload)["chart"]["result"][0]


def _tz(res: dict) -> ZoneInfo:
    return ZoneInfo(res.get("meta", {}).get("exchangeTimezoneName", "America/New_York"))


def null_rows(payload: bytes) -> list[dict]:
    """Rows whose timestamp is there but some of open/high/low/close is empty."""
    res = _result(payload)
    tz = _tz(res)
    q = res["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(res.get("timestamp") or []):
        cols = [c for c in OHLC if (q.get(c) or [None] * (i + 1))[i] is None]
        if cols:
            day = dt.datetime.fromtimestamp(t, dt.UTC).astimezone(tz).date()
            out.append({"date": str(day), "null_columns": cols})
    return out


def url_range(symbol: str, host: str) -> str:
    q = urllib.parse.urlencode(
        {
            "range": "5d",
            "interval": "1d",
            "includeAdjustedClose": "true",
            "events": "div|split",
        }
    )
    return f"https://{host}/v8/finance/chart/{urllib.parse.quote(symbol)}?{q}"


def url_intraday(symbol: str, day: dt.date, host: str) -> str:
    p1 = int(dt.datetime.combine(day, OPEN_ET, ET).timestamp())
    p2 = int(dt.datetime.combine(day, CLOSE_ET, ET).timestamp()) + 60
    q = urllib.parse.urlencode(
        {
            "period1": p1,
            "period2": p2,
            "interval": INTRADAY_INTERVAL,
            "includePrePost": "false",
            "events": "div|split",
        }
    )
    return f"https://{host}/v8/finance/chart/{urllib.parse.quote(symbol)}?{q}"


def events_on(payload: bytes, day: dt.date) -> list[str]:
    """Dividend / split events dated ``day`` in a chart response."""
    res = _result(payload)
    tz = _tz(res)
    out = []
    for kind in ("dividends", "splits"):
        for ev in ((res.get("events") or {}).get(kind) or {}).values():
            t = ev.get("date")
            if t is not None and dt.datetime.fromtimestamp(t, dt.UTC).astimezone(tz).date() == day:
                out.append(kind)
    return out


def from_range(payload: bytes, day: dt.date) -> dict | None:
    """The complete daily row for ``day`` from a range=5d response (adjusted as the main fetch)."""
    from soxl_alert.live.data import parse_chart

    df = parse_chart(payload)
    ts = pd.Timestamp(day)
    if ts not in df.index:
        return None
    r = df.loc[ts]
    return {k: float(r[k]) for k in (*OHLC, "volume", "close_raw")}


def rebuild(payload: bytes, day: dt.date, factor: float) -> tuple[dict | None, dict]:
    """One daily bar from ``day``'s regular-session intraday bars, with the checks."""
    res = _result(payload)
    meta = res.get("meta", {})
    q = res["indicators"]["quote"][0]
    bars = []
    for i, t in enumerate(res.get("timestamp") or []):
        at = dt.datetime.fromtimestamp(t, dt.UTC).astimezone(ET)
        vals = [(q.get(c) or [None] * (i + 1))[i] for c in OHLC]
        if at.date() == day and OPEN_ET <= at.time() < CLOSE_ET and None not in vals:
            v = (q.get("volume") or [None] * (i + 1))[i]
            bars.append((*vals, 0.0 if v is None else float(v)))
    info = {"bars": len(bars), "interval": INTRADAY_INTERVAL}
    if not bars:
        return None, info | {"refused": "no regular-session bars"}
    raw = {
        "open": bars[0][0],
        "high": max(b[1] for b in bars),
        "low": min(b[2] for b in bars),
        "close": bars[-1][3],
        "volume": sum(b[4] for b in bars),
    }
    rmt, rmp = meta.get("regularMarketTime"), meta.get("regularMarketPrice")
    info["regular_market_price"] = rmp
    info["rebuilt_close"] = raw["close"]
    if rmt is None or dt.datetime.fromtimestamp(rmt, dt.UTC).astimezone(ET).date() != day:
        return None, info | {"refused": "regularMarketTime is not that session"}
    if rmp is None or abs(raw["close"] / rmp - 1) > PRICE_TOLERANCE:
        return None, info | {"refused": f"close differs from regularMarketPrice by more than "
                                         f"{PRICE_TOLERANCE:.1%}"}  # fmt: skip
    ev = events_on(payload, day)
    if ev:
        return None, info | {"refused": f"{'/'.join(ev)} on that date"}
    if not np.isfinite(factor) or factor <= 0:
        return None, info | {"refused": "no adjustment factor from the previous row"}
    row = {c: float(raw[c] * factor) for c in OHLC}
    row |= {"volume": float(raw["volume"]), "close_raw": float(raw["close"])}
    return row, info | {"adjustment_factor": factor}


def fill(symbol, day, prev: pd.Series, host, get_with_retry, get, sleep=time.sleep):
    """(row or None, record) for ``symbol``'s null row on ``day``, in the fixed order."""
    record = {"date": str(day), "source": None, "tried": []}
    p5 = get_with_retry(url_range(symbol, host), get, sleep)
    row = from_range(p5, day)
    record["tried"].append({"method": "range_5d", "ok": row is not None})
    if row is not None:
        return row, record | {"source": "range_5d", "values": row}
    factor = float(prev["close"] / prev["close_raw"]) if prev is not None else float("nan")
    pi = get_with_retry(url_intraday(symbol, day, host), get, sleep)
    ev5 = events_on(p5, day)
    row, info = rebuild(pi, day, factor)
    if row is not None and ev5:
        row, info = None, info | {"refused": f"{'/'.join(ev5)} on that date (range_5d events)"}
    record["tried"].append({"method": "intraday_rebuild", "ok": row is not None, **info})
    if row is None:
        return None, record
    return row, record | {"source": "intraday_rebuild", "values": row}
