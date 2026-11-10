"""Sign of a moving average's slope, and the "confirmed flip" rule built on it (study S4,
decision record 31-1). Shared by the R1 label and by the mechanical flat-price projection, so the
two cannot drift apart; neither the label module nor the feature module imports the other.

For an SMA of ``ma`` closes and a slope over ``lag`` sessions (``lag`` <= ``ma``):

    ma * (SMA(t) - SMA(t-lag)) = B(t) = sum_{i<lag} C(t-i) - sum_{i<lag} C(t-ma-i)

The slope SMA(t)/SMA(t-lag) - 1 (the catalog feature ``e_center_slope_5`` for ma 20, lag 5) has
the sign of B(t). B is summed term by term in a fixed order, so equal windows give exactly 0 and a
prefix of the series gives bit-identical values.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MA, LAG = 20, 5


def slope_basis(close: pd.Series, ma: int = MA, lag: int = LAG) -> pd.Series:
    """B(t); NaN until ``ma + lag`` closes exist."""
    if not 1 <= lag <= ma:
        raise ValueError("need 1 <= lag <= ma")
    head = close
    tail = close.shift(ma)
    for i in range(1, lag):
        head = head + close.shift(i)
        tail = tail + close.shift(ma + i)
    return head - tail


def slope_sign(close: pd.Series, ma: int = MA, lag: int = LAG) -> pd.Series:
    """s(t) in {-1, 0, +1}; NaN while B(t) is undefined."""
    return np.sign(slope_basis(close, ma, lag))


def first_run(flags: np.ndarray, confirm: int) -> np.ndarray:
    """``flags``: boolean array (rows, window), column j-1 = session t+j. Returns, per row, the
    1-based column where the first run of ``confirm`` consecutive True columns starts, the whole
    run inside the window; 0 when there is none."""
    f = np.asarray(flags, dtype=bool)
    rows, window = f.shape
    out = np.zeros(rows, dtype=int)
    for start in range(window - confirm, -1, -1):  # descending so the earliest start wins
        run = f[:, start : start + confirm].all(axis=1)
        out[run] = start + 1
    return out
