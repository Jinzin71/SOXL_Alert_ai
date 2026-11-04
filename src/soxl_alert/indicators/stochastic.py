"""Slow stochastic oscillator, e.g. Stochastic(12, 5, 5): %K(12, 5) and %D(5).

fast %K_t = 100 * (C_t - LL_t) / (HH_t - LL_t), with LL/HH the lowest low / highest high of the
last ``k_period`` bars including t.

Two smoothing forms exist in charting packages and the vendor's is NOT confirmed:
- ``sma_of_k`` (TradingView ``ta.sma(ta.stoch(...), smoothK)``, StockCharts "full stochastic"):
  slow %K = SMA(fast %K, k_smoothing).
- ``ratio_of_sums`` (Lane's original form, used by some HTS):
  slow %K = 100 * sum(C - LL, k_smoothing) / sum(HH - LL, k_smoothing).
%D = SMA(slow %K, d_period) in both.

A zero range (HH == LL) makes fast %K undefined; it is left NaN (no value is invented), which
propagates into the smoothing windows that contain it under ``sma_of_k``.

First slow %K at index k_period + k_smoothing - 2; first %D d_period - 1 bars later.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

STOCH_SMOOTHINGS = ("sma_of_k", "ratio_of_sums")


def stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 12,
    k_smoothing: int = 5,
    d_period: int = 5,
    smoothing: str = "sma_of_k",
) -> pd.DataFrame:
    for s in (high, low, close):
        if s.isna().any():
            raise ValueError("high/low/close contain NaN; validate the series first")
    ll = low.rolling(k_period, min_periods=k_period).min()
    hh = high.rolling(k_period, min_periods=k_period).max()
    num = close - ll
    den = hh - ll
    fast_k = 100.0 * num / den.where(den != 0, np.nan)
    if smoothing == "sma_of_k":
        slow_k = fast_k.rolling(k_smoothing, min_periods=k_smoothing).mean()
    elif smoothing == "ratio_of_sums":
        dsum = den.rolling(k_smoothing, min_periods=k_smoothing).sum()
        slow_k = (
            100.0
            * num.rolling(k_smoothing, min_periods=k_smoothing).sum()
            / dsum.where(dsum != 0, np.nan)
        )
    else:
        raise ValueError(f"unknown smoothing {smoothing!r}; choose from {STOCH_SMOOTHINGS}")
    d = slow_k.rolling(d_period, min_periods=d_period).mean()
    return pd.DataFrame({"fast_k": fast_k, "k": slow_k, "d": d}, index=close.index)
