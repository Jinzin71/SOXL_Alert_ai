"""Relative Strength Index and its signal line.

Every value at bar t uses closes up to and including t only (available at the close of t).

Methods. The Meritz MTS chart's RSI(14) is ``cutler``: its plotted line matches it with a median
error of 0.49 points over the screenshot's 106 bars (2026-08-20 value 53.53, chart label 53.5),
against 4.5 for ``wilder`` and 5.2 for ``ema``.
- ``cutler`` (default): plain rolling mean of the last ``period`` gains/losses. Also what the
  user's DPsplit Google Sheet computes. First value at index ``period``.
- ``wilder``: Wilder's smoothing, seeded with the simple mean of the first ``period`` changes, then
  avg_t = (avg_{t-1} * (period - 1) + x_t) / period. TradingView's ``ta.rsi``.
- ``ema``: exponential mean with alpha = 2 / (period + 1), seeded like ``wilder``.

Edge cases follow TradingView: avg_loss == 0 -> 100; else avg_gain == 0 -> 0.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from soxl_alert.indicators.moving_average import ema, sma

RSI_METHODS = ("wilder", "cutler", "ema")


def _check_series(close: pd.Series, period: int) -> np.ndarray:
    if period < 1:
        raise ValueError("period must be >= 1")
    values = close.to_numpy(dtype=float)
    if np.isnan(values).any():
        raise ValueError("close contains NaN; validate and clean the series before indicators")
    return values


def _seeded_recursive(x: np.ndarray, period: int, alpha: float) -> np.ndarray:
    """x[0] is the empty first-diff slot. Seed at index ``period`` with mean(x[1 : period + 1])."""
    out = np.full(len(x), np.nan)
    if len(x) <= period:
        return out
    avg = x[1 : period + 1].mean()
    out[period] = avg
    for i in range(period + 1, len(x)):
        avg = avg + alpha * (x[i] - avg)
        out[i] = avg
    return out


def _ratio_to_rsi(gain: np.ndarray, loss: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        rsi = 100.0 - 100.0 / (1.0 + gain / loss)
    rsi = np.where(loss == 0, 100.0, rsi)
    rsi = np.where((loss != 0) & (gain == 0), 0.0, rsi)
    rsi = np.where(np.isnan(gain) | np.isnan(loss), np.nan, rsi)
    return rsi


def rsi(close: pd.Series, period: int = 14, method: str = "cutler") -> pd.Series:
    values = _check_series(close, period)
    diff = np.diff(values, prepend=np.nan)
    gains = np.where(diff > 0, diff, 0.0)
    losses = np.where(diff < 0, -diff, 0.0)
    gains[0] = losses[0] = np.nan
    if method == "wilder":
        g = _seeded_recursive(gains, period, 1.0 / period)
        lo = _seeded_recursive(losses, period, 1.0 / period)
    elif method == "ema":
        g = _seeded_recursive(gains, period, 2.0 / (period + 1))
        lo = _seeded_recursive(losses, period, 2.0 / (period + 1))
    elif method == "cutler":
        g = pd.Series(gains).rolling(period, min_periods=period).mean().to_numpy()
        lo = pd.Series(losses).rolling(period, min_periods=period).mean().to_numpy()
    else:
        raise ValueError(f"unknown RSI method {method!r}; choose from {RSI_METHODS}")
    return pd.Series(_ratio_to_rsi(g, lo), index=close.index, name=f"rsi_{method}_{period}")


def rsi_signal(rsi_values: pd.Series, period: int = 9, method: str = "ema") -> pd.Series:
    """Signal line of the RSI. ``ema`` (Meritz, verified): alpha=2/(n+1), SMA-seeded;
    ``sma``: rolling mean. The first value appears once ``period`` RSI values exist."""
    if method == "sma":
        sig = sma(rsi_values, period)
    elif method == "ema":
        sig = ema(rsi_values, period)
    else:
        raise ValueError(f"unknown signal method {method!r}; choose sma or ema")
    return sig.rename(f"rsi_signal_{method}_{period}")
