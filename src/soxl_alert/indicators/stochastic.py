"""Slow stochastic oscillator, e.g. the Meritz chart's Sto %K(12,5) / Sto %D(5).

fast %K_t = 100 * (C_t - LL_t) / (HH_t - LL_t), with LL/HH the lowest low / highest high of the
last ``k_period`` bars including t.

Smoothing of %K (``smoothing``):
- ``ema`` (Meritz MTS, verified against the user's chart screenshot of 2026-08-20):
  slow %K = EMA(fast %K, span=k_smoothing).
- ``sma_of_k`` (TradingView ``ta.sma(ta.stoch(...), smoothK)``, StockCharts "full stochastic"):
  slow %K = SMA(fast %K, k_smoothing).
- ``ratio_of_sums`` (Lane's original form):
  slow %K = 100 * sum(C - LL, k_smoothing) / sum(HH - LL, k_smoothing).

%D (``d_method``): ``ema`` (Meritz, verified) or ``sma`` = SMA(slow %K, d_period).

A zero range (HH == LL) makes fast %K undefined; it is left NaN (no value is invented).

First slow %K at index k_period + k_smoothing - 2; first %D d_period - 1 bars later.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from soxl_alert.indicators.moving_average import ema, sma

STOCH_SMOOTHINGS = ("ema", "sma_of_k", "ratio_of_sums")
D_METHODS = ("ema", "sma")


def stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 12,
    k_smoothing: int = 5,
    d_period: int = 5,
    smoothing: str = "ema",
    d_method: str = "ema",
) -> pd.DataFrame:
    for s in (high, low, close):
        if s.isna().any():
            raise ValueError("high/low/close contain NaN; validate the series first")
    ll = low.rolling(k_period, min_periods=k_period).min()
    hh = high.rolling(k_period, min_periods=k_period).max()
    num = close - ll
    den = hh - ll
    fast_k = 100.0 * num / den.where(den != 0, np.nan)
    if smoothing == "ema":
        slow_k = ema(fast_k, k_smoothing)
    elif smoothing == "sma_of_k":
        slow_k = sma(fast_k, k_smoothing)
    elif smoothing == "ratio_of_sums":
        dsum = den.rolling(k_smoothing, min_periods=k_smoothing).sum()
        slow_k = (
            100.0
            * num.rolling(k_smoothing, min_periods=k_smoothing).sum()
            / dsum.where(dsum != 0, np.nan)
        )
    else:
        raise ValueError(f"unknown smoothing {smoothing!r}; choose from {STOCH_SMOOTHINGS}")
    if d_method == "ema":
        d = ema(slow_k, d_period)
    elif d_method == "sma":
        d = sma(slow_k, d_period)
    else:
        raise ValueError(f"unknown d_method {d_method!r}; choose from {D_METHODS}")
    return pd.DataFrame({"fast_k": fast_k, "k": slow_k, "d": d}, index=close.index)
