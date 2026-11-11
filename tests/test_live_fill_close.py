"""A daily row with only the close empty (decision record 30 addendum 2): ``close_from_meta`` first
(the response's regularMarketPrice after the close, inside the row's low~high, no dividend or
split), then ``range_5d`` and ``intraday_rebuild``, whose close is now regularMarketPrice checked
against the rebuilt range and within 1% of the last 5-minute bar. Uses the 2026-11-10 SOXL values
seen in dry-run run 42937592969 (last bar 55.90, regularMarketPrice 56.06). No network."""

import datetime as dt
import json
import urllib.parse as up
from pathlib import Path

import pytest
import test_live_briefing as TB
from test_live_briefing import _with_dividend, mock_market, ok_post, run, yahoo

from soxl_alert.live import data as D
from soxl_alert.live import fill as FL

root, cfg = TB.root, TB.cfg  # fixtures


def close_only(base, symbols=("SOXL",), rmp_scale=1.0, rmt=None, dividend=False, volume=True):
    """Wrap a fake chart API: the main daily response of ``symbols`` has only its last close (and
    adjclose) empty, and its meta carries regularMarketPrice = the real close x ``rmp_scale``."""

    def get(url, timeout=30.0):
        p = base(url, timeout)
        sym = up.unquote(url.split("/chart/")[1].split("?")[0])
        qs = up.parse_qs(url.split("?")[1])
        if sym not in symbols or "period1" not in qs or qs.get("interval") != ["1d"]:
            return p
        doc = json.loads(p)
        res = doc["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        c = q["close"][-1]
        q["close"][-1] = None
        if not volume:
            q["volume"][-1] = None
        res["indicators"]["adjclose"][0]["adjclose"][-1] = None
        res["meta"]["regularMarketPrice"] = c * rmp_scale
        if rmt is not None:
            res["meta"]["regularMarketTime"] = rmt
        p = json.dumps(doc).encode()
        if dividend:
            day = dt.datetime.fromtimestamp(res["timestamp"][-1], D.ET).date()
            p = _with_dividend(p, day)
        return p

    return get


def et(day, h, m=0):
    return int(dt.datetime.combine(day, dt.time(h, m), D.ET).timestamp())


LAST = dt.date(2026, 11, 6)  # the mock market's last session (Friday)


def soxl(res):
    return json.loads(Path(res["json"]).read_text())["tickers"]["SOXL"]


def attempt(res):
    return res["fetch_attempts"][-1]["tickers"]["SOXL"]


# ----------------------------------------------------------------------------- close_from_meta
def test_only_the_close_empty_is_filled_from_meta(root, cfg):
    m = mock_market()
    urls = []
    g = close_only(yahoo(m, urls=urls))
    res = run(root, cfg, send=True, post=ok_post([]), getter=g)
    assert res["status"] == "BRIEFED"
    st = soxl(res)
    assert st["row_state"] == "filled" and st["filled_source"] == "close_from_meta"
    assert [t["method"] for t in st["fill_tried"]] == ["close_from_meta"]
    assert not [u for u in urls if "range=5d" in u or "interval=5m" in u]  # nothing else asked
    frames, manifest = D.load(root)
    dates, c, v = m["SOXL"]
    last = frames["soxl"].iloc[-1]
    assert frames["soxl"].index[-1].date() == dates[-1]
    assert last["close_raw"] == pytest.approx(c[-1])  # = regularMarketPrice
    assert last["close"] == pytest.approx(c[-1] * 0.98)  # previous complete row's factor
    for col, want in (("open", c[-1] * 0.995), ("high", c[-1] * 1.03), ("low", c[-1] * 0.97)):
        assert last[col] == pytest.approx(want * 0.98)  # the row's own values
    assert last["volume"] == pytest.approx(v[-1])
    f = manifest["files"]["soxl.csv"]["filled"]
    assert f["source"] == "close_from_meta" and f["tried"][0]["regular_market_price"] == (
        pytest.approx(c[-1])
    )
    assert all("events=div%7Csplit" in u for u in urls if "period1" in u and "interval=1d" in u)


def test_a_regular_market_time_before_the_close_is_refused(root, cfg):
    g = close_only(yahoo(mock_market(), null_5d=("SOXL",)), rmt=et(LAST, 15, 55))
    res = run(root, cfg, send=True, post=ok_post([]), getter=g)
    st = soxl(res)
    first = st["fill_tried"][0]
    assert first["method"] == "close_from_meta" and not first["ok"]
    assert "before the 16:00 ET close" in first["refused"]
    assert [t["method"] for t in st["fill_tried"]] == [
        "close_from_meta",
        "range_5d",
        "intraday_rebuild",
    ]
    assert st["filled_source"] == "intraday_rebuild"  # the later step still fills it


def test_a_regular_market_time_at_or_after_the_next_open_is_refused(root, cfg):
    nxt = dt.date(2026, 11, 9)  # Monday
    g = close_only(yahoo(mock_market(), null_5d=("SOXL",)), rmt=et(nxt, 9, 30))
    res = run(root, cfg, send=True, post=ok_post([]), getter=g)
    first = soxl(res)["fill_tried"][0]
    assert not first["ok"] and "next session's open" in first["refused"]


@pytest.mark.parametrize("scale", [1.04, 0.96])
def test_a_price_outside_the_row_range_is_refused(root, cfg, scale):
    g = close_only(yahoo(mock_market(), null_5d=("SOXL",)), rmp_scale=scale)
    res = run(root, cfg, send=True, post=ok_post([]), getter=g)
    first = soxl(res)["fill_tried"][0]
    assert not first["ok"] and "outside the row's low~high" in first["refused"]


def test_a_dividend_day_is_refused_by_every_step(root, cfg):
    base = yahoo(mock_market(), null_5d=("SOXL",), dividend=("SOXL",))
    res = run(root, cfg, send=True, post=ok_post([]), getter=close_only(base, dividend=True))
    assert res["status"] == "NO_DATA" and res["missing"] == ["SOXL"]
    a = attempt(res)
    assert a["row_state"] == "null" and a["null_columns"] == ["close"]
    first = a["fill_tried"][0]
    assert first["method"] == "close_from_meta" and "dividends on that date" in first["refused"]
    assert "dividends" in a["fill_tried"][-1]["refused"]


def test_an_empty_volume_is_not_made_up(root, cfg):
    g = close_only(yahoo(mock_market(), null_5d=("SOXL",)), volume=False)
    res = run(root, cfg, send=True, post=ok_post([]), getter=g)
    first = soxl(res)["fill_tried"][0]
    assert not first["ok"] and "volume" in first["refused"]


def test_all_four_prices_empty_skips_close_from_meta(root, cfg):
    g = yahoo(mock_market(), null_last=("SOXL",), null_5d=("SOXL",))
    res = run(root, cfg, send=True, post=ok_post([]), getter=g)
    st = soxl(res)
    assert [t["method"] for t in st["fill_tried"]] == ["range_5d", "intraday_rebuild"]
    assert st["filled_source"] == "intraday_rebuild"


# ----------------------------------------------------------------------------- intraday_rebuild
DAY = dt.date(2026, 11, 10)


def bars(last_close=55.90, rmp=56.06, high=57.80, low=54.70, rmt_day=DAY):
    """78 regular-session 5-minute bars of 2026-11-10 ending at ``last_close``."""
    start = dt.datetime.combine(DAY, dt.time(9, 30), D.ET)
    ts = [int((start + dt.timedelta(minutes=5 * i)).timestamp()) for i in range(78)]
    mid = (high + low) / 2
    close = [mid] * 77 + [last_close]
    h = [mid] * 78
    h[30] = high
    lo = [mid] * 78
    lo[50] = low
    return json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "exchangeTimezoneName": "America/New_York",
                            "regularMarketTime": et(rmt_day, 16),
                            "regularMarketPrice": rmp,
                        },
                        "timestamp": ts,
                        "indicators": {
                            "quote": [
                                {
                                    "open": [mid] * 78,
                                    "high": h,
                                    "low": lo,
                                    "close": close,
                                    "volume": [1e6] * 78,
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }
    ).encode()


def test_the_1110_soxl_values_now_pass():
    row, info = FL.rebuild(bars(), DAY, 0.99)
    assert row is not None, info
    assert row["close_raw"] == 56.06 and row["close"] == pytest.approx(56.06 * 0.99)
    assert row["high"] == pytest.approx(57.80 * 0.99) and row["low"] == pytest.approx(54.70 * 0.99)
    assert info["regular_market_price"] == 56.06 and info["last_bar_close"] == 55.90
    assert info["close_diff"] == pytest.approx(55.90 / 56.06 - 1)  # -0.29%
    assert row["volume"] == 78e6


def test_more_than_1_percent_from_the_last_bar_is_refused():
    row, info = FL.rebuild(bars(last_close=55.40, rmp=56.06), DAY, 1.0)  # -1.18%
    assert row is None and "1.0%" in info["refused"]
    assert info["close_diff"] == pytest.approx(55.40 / 56.06 - 1)


def test_a_price_outside_the_rebuilt_range_is_refused():
    row, info = FL.rebuild(bars(last_close=56.30, rmp=56.50, high=56.40), DAY, 1.0)
    assert row is None and "outside the rebuilt low~high" in info["refused"]


def test_another_session_time_is_still_refused():
    row, info = FL.rebuild(bars(rmt_day=dt.date(2026, 11, 11)), DAY, 1.0)
    assert row is None and "not that session" in info["refused"]
