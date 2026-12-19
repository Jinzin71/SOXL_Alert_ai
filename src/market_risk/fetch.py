"""Live inputs from public endpoints (no API keys).

- FRED: Nasdaq Composite, S&P 500, WTI spot, 10y Treasury yield (published with a lag of about
  a day; WTI several days). Yahoo was dropped after it answered 429 to the cloud runner.
- Cboe VIX daily history CSV (FRED VIXCLS as fallback).
- FRED graph CSV: ICE BofA US High Yield OAS, total and by rating (BB, B, CCC & lower), in %.
- Cboe futures daily settlement CSV: monthly VX futures (term structure).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import time
import urllib.error
import urllib.request

USER_AGENT = "market-risk-check/1.0 (personal daily report; GitHub Actions)"
TIMEOUT_S = 30

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={ids}"
CBOE_VX = "https://www-api.cboe.com/us/futures/market_statistics/settlement/csv?dt={day}"

CBOE_VIX = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
QUOTES = {
    "nasdaq": "NASDAQCOM",
    "spx": "SP500",
    "wti": "DCOILWTICO",
    "ust10": "DGS10",
    "vix": "VIXCLS",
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


def fred_series(sid: str, start: dt.date | None = None, get=http_get):
    raw = parse_fred(_retry(FRED.format(ids=sid), get)).get(sid, [])
    return [(d, v) for d, v in raw if start is None or d >= start]


def parse_cboe_vix(payload: bytes) -> list[tuple[dt.date, float]]:
    out = []
    for row in csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))):
        try:
            m, d, y = (int(x) for x in row["DATE"].split("/"))
            out.append((dt.date(y, m, d), float(row["CLOSE"])))
        except (KeyError, ValueError):
            continue
    return sorted(out)


def series(key: str, start: dt.date, get=http_get) -> tuple[list[tuple[dt.date, float]], str]:
    """Daily closes for one input: FRED, except VIX which tries Cboe first."""
    if key == "vix":
        try:
            s = [x for x in parse_cboe_vix(_retry(CBOE_VIX, get)) if x[0] >= start]
            if s:
                return s, "Cboe"
        except Exception:  # noqa: BLE001 (fall back to FRED VIXCLS)
            pass
    return fred_series(QUOTES[key], start, get), "FRED"


def fred_oas(start: dt.date, get=http_get) -> dict[str, list[tuple[dt.date, float]]]:
    # One series per request and no cosd: the multi-series / date-filtered form answered 403
    # from the cloud runner (2026-12-19 test run); the plain single-series CSV answered 200.
    out = {}
    for k, sid in OAS.items():
        out[k] = fred_series(sid, start, get)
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


CBOE_VX_PAGE = "https://www.cboe.com/us/futures/market_statistics/settlement/"
_PAGE_DAY = re.compile(r"Settlement Prices for (\d{4}-\d{2}-\d{2})")
_PAGE_ROW = re.compile(r"(VX/[FGHJKMNQUVXZ]\d)\s*-\s*(\d{4}-\d{2}-\d{2})\s*\|?\s*([\d.]+)")


def parse_vx_page(payload: bytes) -> dict[dt.date, list[tuple[str, dt.date, float]]]:
    """Fallback: the public settlement page (latest two sessions), tags stripped."""
    text = re.sub(r"<[^>]+>", " ", payload.decode("utf-8", "replace"))
    text = re.sub(r"\s+", " ", text)
    out: dict[dt.date, list] = {}
    parts = _PAGE_DAY.split(text)
    for day, body in zip(parts[1::2], parts[2::2], strict=False):
        body = body.split("VXM ")[0]
        rows = [(s, dt.date.fromisoformat(e), float(p)) for s, e, p in _PAGE_ROW.findall(body)]
        if rows:
            out.setdefault(dt.date.fromisoformat(day), sorted(rows, key=lambda x: x[1]))
    return out


def vx_curve(day: dt.date, get=http_get) -> list[tuple[str, dt.date, float]]:
    return parse_vx(_retry(CBOE_VX.format(day=day.isoformat()), get))


def second_month(curve: list[tuple[str, dt.date, float]], session: dt.date):
    """The second monthly contract still trading after ``session`` (front = first)."""
    live = [c for c in curve if c[1] > session]
    return live[1] if len(live) >= 2 else None
