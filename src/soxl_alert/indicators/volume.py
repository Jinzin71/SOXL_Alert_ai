"""Volume moving averages and ratios.

``volume_ratio(v, n)`` = v_t / SMA(v, n). With ``include_current=True`` (default) the average
includes bar t (both known at the close of t). With ``False`` it uses bars t-n..t-1, so the ratio
compares today against a baseline that today cannot move.

Zero volume (close-only bars) makes a ratio meaningless; the average of an all-zero window is 0
and the ratio is left NaN rather than infinite.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def volume_sma(volume: pd.Series, period: int, include_current: bool = True) -> pd.Series:
    if volume.isna().any():
        raise ValueError("volume contains NaN")
    base = volume if include_current else volume.shift(1)
    return base.rolling(period, min_periods=period).mean().rename(f"volume_sma_{period}")


def volume_ratio(volume: pd.Series, period: int, include_current: bool = True) -> pd.Series:
    avg = volume_sma(volume, period, include_current)
    ratio = volume / avg.where(avg > 0, np.nan)
    return ratio.rename(f"volume_ratio_{period}")
