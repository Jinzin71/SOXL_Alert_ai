"""The chart's indicator set, computed exactly as the user's Meritz MTS chart draws it.

Settings come from ``config/default.yaml`` (``indicators.chart``), which mirrors the screenshot:
MA 5 / 20, E_상한·E_중심·E_하한(20, 15.00, 15.00), RSI(14) + Signal(9), Sto %K(12,5) / %D(5),
volume.

``warm`` marks bars usable for research: at least ``warmup_sessions`` bars after the first bar of
the series AND every indicator defined. The 130-session default was approved on 2026-11-04; it is
far longer than the chart set needs (see docs/indicator_definitions.md) and kept as a conservative
margin for the EMA-based lines and for Phase 2 features built on top.
"""

from __future__ import annotations

import pandas as pd

from soxl_alert.indicators.moving_average import sma
from soxl_alert.indicators.price_bands import VendorEBand
from soxl_alert.indicators.rsi import rsi, rsi_signal
from soxl_alert.indicators.stochastic import stochastic
from soxl_alert.indicators.volume import volume_ratio, volume_sma

DEFAULT_CHART = {
    "price_ma": [5, 20],
    "e_band": {"period": 20, "upper_percent": 15.0, "lower_percent": 15.0},
    "rsi": {"period": 14, "method": "cutler", "signal_period": 9, "signal_method": "ema"},
    "stochastic": {
        "k_period": 12,
        "k_smoothing": 5,
        "d_period": 5,
        "smoothing": "ema",
        "d_method": "ema",
    },
    "volume_ma": [5, 20],
}


def chart_indicators(
    ohlcv: pd.DataFrame, chart: dict | None = None, warmup_sessions: int = 130
) -> pd.DataFrame:
    c = {**DEFAULT_CHART, **(chart or {})}
    close = ohlcv["close"]
    out = pd.DataFrame(index=ohlcv.index)
    for n in c["price_ma"]:
        out[f"ma_{n}"] = sma(close, n)
    band = VendorEBand(**c["e_band"]).compute(ohlcv)
    out["e_upper"], out["e_center"], out["e_lower"] = band["upper"], band["center"], band["lower"]
    r = c["rsi"]
    out["rsi"] = rsi(close, r["period"], r["method"])
    out["rsi_signal"] = rsi_signal(out["rsi"], r["signal_period"], r["signal_method"])
    s = c["stochastic"]
    st = stochastic(
        ohlcv["high"],
        ohlcv["low"],
        close,
        s["k_period"],
        s["k_smoothing"],
        s["d_period"],
        s["smoothing"],
        s["d_method"],
    )
    out["sto_k"], out["sto_d"] = st["k"], st["d"]
    if "volume" in ohlcv:
        out["volume"] = ohlcv["volume"]
        for n in c["volume_ma"]:
            out[f"volume_ma_{n}"] = volume_sma(ohlcv["volume"], n)
            out[f"volume_ratio_{n}"] = volume_ratio(ohlcv["volume"], n)
    position = pd.Series(range(len(out)), index=out.index)
    out["warm"] = (position >= warmup_sessions) & out.notna().all(axis=1)
    return out
