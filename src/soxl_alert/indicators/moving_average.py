"""Simple and exponential moving averages shared by the indicators.

``ema(x, span)`` uses alpha = 2 / (span + 1). It is seeded with the simple mean of the first
``span`` valid values (so the first output appears at the span-th valid value, like an SMA) and
then recurses avg = avg + alpha * (x - avg). Leading NaNs are skipped. A NaN after the seed (for
example an undefined stochastic on a zero-range window) yields NaN at that bar and leaves the
running average unchanged; nothing is invented for it.

The seeding convention of the Meritz chart is not observable; after a few times ``span`` bars its
influence is below display precision (see docs/indicator_definitions.md).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(x: pd.Series, period: int) -> pd.Series:
    if period < 1:
        raise ValueError("period must be >= 1")
    return x.rolling(period, min_periods=period).mean()


def ema(x: pd.Series, span: int) -> pd.Series:
    if span < 1:
        raise ValueError("span must be >= 1")
    values = x.to_numpy(dtype=float)
    out = np.full(len(values), np.nan)
    valid = np.flatnonzero(~np.isnan(values))
    if len(valid) >= span:
        seed_idx = valid[span - 1]
        avg = values[valid[:span]].mean()
        out[seed_idx] = avg
        alpha = 2.0 / (span + 1)
        for i in range(seed_idx + 1, len(values)):
            v = values[i]
            if np.isnan(v):
                continue
            avg += alpha * (v - avg)
            out[i] = avg
    return pd.Series(out, index=x.index)
