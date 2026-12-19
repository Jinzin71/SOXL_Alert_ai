"""Live inputs from public endpoints (no API keys).

- Yahoo Finance chart API: ^IXIC, ^GSPC, CL=F (WTI front month), ^TNX (10y yield, %), ^VIX.
- FRED graph CSV: ICE BofA US High Yield OAS, total and by rating (BB, B, CCC & lower), in %.
- Cboe futures daily settlement CSV: monthly VX futures (term structure).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import time
import urllib.error
import urllib.request

USER_AGENT = "market-risk-check/1.0 (personal daily report; GitHub Actions)"
TIMEOUT_S = 30

YAHOO = "https://query{host}.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={ids}"
CBOE_VX = "https://www-api.cboe.com/us/futures/market_statistics/settlement/csv?dt={day}"

TICKERS = {
    "nasdaq": "^IXIC",
    "spx": "^GSPC",
    "wti": "CL=F",
    "ust10": "^TNX",
    "vix": "^VIX",
}
OAS = {
    "hy": "BAMLH0A0HYM2",
    "bb": "BAMLH0A1HYBB",
    "b": "BAMLH0A2HYB",
    "ccc": "BAMLH0A3HYC",
}
MONTHLY_VX = re.compile(r"^VX/([FGHJKMNQUVXZ])(\d)$")


def http_get(url: str, timeout: float = TIMEOUT_S) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https hosts)
        return r.read()


def _retry(url: str, get=http_get, tries: int = 3, sleep=time.sleep) -> bytes:
    last: Exception | None = None
    for i in range(tries):
        try:
            return get(url)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = e
            if i + 1 < tries:
                sleep(5 * (i + 1))
    raise RuntimeError(f"GET failed: {url.split('?')[0]}: {type(last).__name__}")


# --- Yahoo -----------------------------------------------------------------------------------


def parse_yahoo(payload: bytes) -> list[tuple[dt.date, float]]:
    """(US session date, close) pairs, oldest first; bars without a close are dropped."""
    res = json.loads(payload)["chart"]["result"][0]
    gmtoff = int(res.get("meta", {}).get("gmtoffset", -18000))
    closes = res["indicators"]["quote"][0]["close"]
    out = []
    for t, c in zip(res.get("timestamp") or [], closes, strict=False):
        if c is None:
            continue
        day = dt.datetime.fromtimestamp(t + gmtoff, dt.UTC).date()
        out.append((day, float(c)))
    # one row per session (an intraday last bar can repeat the session date)
    dedup: dict[dt.date, float] = {}
    for d, c in out:
        dedup[d] = c
    return sorted(dedup.items())


def yahoo(symbol: str, rng: str = "6mo", get=http_get) -> list[tuple[dt.date, float]]:
    sym = urllib.request.quote(symbol, safe="")
    try:
        return parse_yahoo(_retry(YAHOO.format(host=1, sym=sym, rng=rng), get))
    except Exception:  # noqa: BLE001 (second public host, same API)
        return parse_yahoo(_retry(YAHOO.format(host=2, sym=sym, rng=rng), get))


# --- FRED ------------------------------------------------------------------------------------


def parse_fred(payload: bytes) -> dict[str, list[tuple[dt.date, float]]]:
    rows = list(csv.reader(io.StringIO(payload.decode("utf-8"))))
    header, body = rows[0], rows[1:]
    out: dict[str, list[tuple[dt.date, float]]] = {h: [] for h in header[1:]}
    for r in body:
        if not r:
            continue
        day = dt.date.fromisoformat(r[0])
        for h, v in zip(header[1:], r[1:], strict=False):
            if v not in ("", "."):
                out[h].append((day, float(v)))
    return out


def fred_oas(start: dt.date, get=http_get) -> dict[str, list[tuple[dt.date, float]]]:
    # One series per request and no cosd: the multi-series / date-filtered form answered 403
    # from the cloud runner (2026-12-19 test run); the plain single-series CSV answered 200.
    out = {}
    for k, sid in OAS.items():
        raw = parse_fred(_retry(FRED.format(ids=sid), get))
        out[k] = [(d, v) for d, v in raw.get(sid, []) if d >= start]
    return out


# --- Cboe VX ---------------------------------------------------------------------------------


def _col(row: dict, *words: str) -> str | None:
    for k, v in row.items():
        kl = (k or "").strip().lower()
        if all(w in kl for w in words):
            return (v or "").strip()
    return None


def parse_vx(payload: bytes) -> list[tuple[str, dt.date, float]]:
    """Monthly VX futures as (symbol, expiration, settlement), nearest expiration first."""
    text = payload.decode("utf-8-sig")
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        sym = _col(row, "symbol") or ""
        if not MONTHLY_VX.match(sym):
            continue
        exp = _col(row, "expir")
        price = _col(row, "price") or _col(row, "settle")
        if not exp or not price:
            continue
        try:
            out.append((sym, dt.date.fromisoformat(exp[:10]), float(price)))
        except ValueError:
            continue
    return sorted(out, key=lambda x: x[1])


def vx_curve(day: dt.date, get=http_get) -> list[tuple[str, dt.date, float]]:
    return parse_vx(_retry(CBOE_VX.format(day=day.isoformat()), get))


def second_month(curve: list[tuple[str, dt.date, float]], session: dt.date):
    """The second monthly contract still trading after ``session`` (front = first)."""
    live = [c for c in curve if c[1] > session]
    return live[1] if len(live) >= 2 else None
