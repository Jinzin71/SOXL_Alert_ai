"""Swing / counter-trend indicators and the swing conditions (decision record 37).

Added beside the MTS chart indicators, not instead of them: Bollinger(20, 2.0) on the adjusted
close (``indicators.price_bands.BollingerBand``, population std) and SMA60. RSI(14, 9) and the
slow stochastic (12, 5, 5) are the MTS definitions themselves (``indicators.suite.
chart_indicators``), reused unchanged. The E-band is not replaced and the vendor-chart test is not
touched.

Swing conditions on the session t, each looking at t, t-1 and t-2 (``WINDOW`` = 3):

- C1 Bollinger lower-band return: R(u) = close(u-1) < lower(u-1) and close(u) >= lower(u);
  C1(t) = some R(u) in the window and close(t) >= lower(t).
- C2 RSI oversold cross: X(u) = RSI(u-1) <= Signal(u-1), RSI(u) > Signal(u), RSI(u-1) <= 30.
- C3 stochastic low cross: Y(u) = %K(u-1) <= %D(u-1), %K(u) > %D(u), %K(u-1) <= 20.

A condition is NaN where its inputs are not yet defined. Descriptive only: no stage, threshold,
model or calibration uses them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from soxl_alert.features.build import FeatureSpec, _Collector, pct_rank
from soxl_alert.indicators.moving_average import sma
from soxl_alert.indicators.price_bands import BollingerBand
from soxl_alert.indicators.suite import chart_indicators

BB_PERIOD, BB_K = 20, 2.0
MA_LONG, SLOPE_LAG = 60, 5
WINDOW = 3
RSI_FLOOR, STO_FLOOR = 30.0, 20.0
S = ("soxl",)
CONDITIONS = ("swing_c1", "swing_c2", "swing_c3")
NAMES_KO = {
    "swing_c1": "볼린저 하단 복귀",
    "swing_c2": "RSI 과매도 교차",
    "swing_c3": "Sto 침체권 교차",
}


def _within(event: pd.Series) -> pd.Series:
    """1 if the event happened on t, t-1 or t-2; NaN while the window holds an undefined day."""
    known = event.notna()
    hit = event.fillna(0).astype(bool)
    any_hit = hit | hit.shift(1, fill_value=False) | hit.shift(2, fill_value=False)
    defined = known & known.shift(1, fill_value=False) & known.shift(2, fill_value=False)
    return any_hit.astype(float).where(defined)


def _cross_up(a: pd.Series, b: pd.Series, floor: float) -> pd.Series:
    """a crosses above b on u, with a(u-1) <= floor (the day before the cross)."""
    pa, pb = a.shift(1), b.shift(1)
    known = a.notna() & b.notna() & pa.notna() & pb.notna()
    ev = (pa <= pb) & (a > b) & (pa <= floor)
    return ev.astype(float).where(known)


def build_swing_features(
    ohlcv: pd.DataFrame, chart: dict | None = None, ind: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, list[FeatureSpec]]:
    """The swing indicators and conditions of every row (each from bars up to that row only)."""
    c = ohlcv["close"]
    ind = chart_indicators(ohlcv, chart) if ind is None else ind
    f = _Collector(ohlcv.index)
    bb = BollingerBand(period=BB_PERIOD, k=BB_K).compute(ohlcv)
    up, mid, lo = bb["upper"], bb["center"], bb["lower"]
    width = (up - lo) / mid
    f.add("bb_mid", mid, "swing", "Bollinger(20, 2.0) center = SMA20 of close", "sma20(c)",
          "price", S, BB_PERIOD)  # fmt: skip
    f.add("bb_upper", up, "swing", "Bollinger upper band, population std (ddof=0)",
          "sma20 + 2*std0_20", "price", S, BB_PERIOD)  # fmt: skip
    f.add("bb_lower", lo, "swing", "Bollinger lower band, population std (ddof=0)",
          "sma20 - 2*std0_20", "price", S, BB_PERIOD)  # fmt: skip
    f.add("bb_pct_b", (c - lo) / (up - lo), "swing", "Bollinger %B",
          "(c-lower)/(upper-lower)", "ratio", S, BB_PERIOD)  # fmt: skip
    f.add("bb_band_width", width, "swing", "Bollinger band width / center",
          "(upper-lower)/sma20", "fraction", S, BB_PERIOD)  # fmt: skip
    f.add("bb_band_width_rank_252", pct_rank(width, 252), "swing",
          "Percentile of the band width within the last 252 sessions (incl. t)",
          "rank(width, 252)", "0..1", S, BB_PERIOD + 251)  # fmt: skip
    m60 = sma(c, MA_LONG)
    f.add("sma60", m60, "swing", "60-session simple moving average of close", "sma60(c)",
          "price", S, MA_LONG)  # fmt: skip
    f.add("sma60_slope_sign", np.sign(m60 - m60.shift(SLOPE_LAG)), "swing",
          "Sign of the 5-session change of SMA60", "sign(sma60_t - sma60_(t-5))", "-1/0/1",
          S, MA_LONG + SLOPE_LAG)  # fmt: skip
    f.add("sma60_distance", c / m60 - 1, "swing", "Close relative to SMA60",
          "c/sma60 - 1", "fraction", S, MA_LONG)  # fmt: skip
    prev_c, prev_lo = c.shift(1), lo.shift(1)
    known = c.notna() & lo.notna() & prev_c.notna() & prev_lo.notna()
    ret = ((prev_c < prev_lo) & (c >= lo)).astype(float).where(known)
    c1 = (_within(ret).astype(bool) & (c >= lo)).astype(float).where(_within(ret).notna())
    c2 = _within(_cross_up(ind["rsi"], ind["rsi_signal"], RSI_FLOOR))
    c3 = _within(_cross_up(ind["sto_k"], ind["sto_d"], STO_FLOOR))
    f.add("swing_c1", c1, "swing", "Bollinger lower-band return within 3 sessions, close above "
          "the lower band today", "any R(t-2..t) and c_t>=lower_t", "0/1", S,
          BB_PERIOD + WINDOW)  # fmt: skip
    f.add(
        "swing_c2",
        c2,
        "swing",
        "RSI crossed above Signal from RSI <= 30 within 3 sessions",
        "any(rsi_(u-1)<=sig_(u-1), rsi_u>sig_u, rsi_(u-1)<=30)",
        "0/1",
        S,
        14 + 9 + WINDOW,
    )
    f.add(
        "swing_c3",
        c3,
        "swing",
        "%K crossed above %D from %K <= 20 within 3 sessions",
        "any(k_(u-1)<=d_(u-1), k_u>d_u, k_(u-1)<=20)",
        "0/1",
        S,
        12 + 5 + 5 + WINDOW,
    )
    cnt = f.frame[list(CONDITIONS)].sum(axis=1, min_count=3)
    f.add("swing_count", cnt, "swing", "Number of swing conditions met (C1+C2+C3)",
          "c1+c2+c3", "0..3", S, max(BB_PERIOD, 14 + 9, 12 + 5 + 5) + WINDOW)  # fmt: skip
    return f.frame, f.specs


def forward_returns(close: pd.Series, horizons=(5, 10, 20)) -> pd.DataFrame:
    """C(t+h)/C(t) - 1 (NaN for the last h rows): the outcome the report and the log describe."""
    return pd.DataFrame({f"ret_{h}": close.shift(-h) / close - 1 for h in horizons})
