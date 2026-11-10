"""Study S4 targets (decision record 31-1), built the way ``labels.events`` builds its labels:
the decision is taken after the close of t, a label reads bars up to its end t1 = t+h and nothing
later, and the last h rows are unknown (NaN). This module reads closes only and never imports
``soxl_alert.features``.

R1, slope flip (h = 10). s(t) = sign of the 5-session slope of SMA20 (``indicators.slope``).
Rows with s(t) = 0 are not samples. Event: some u in t+1..t+8 with s(u) = s(u+1) = s(u+2) = -s(t),
i.e. the opposite sign holds for three consecutive sessions, all inside t+1..t+10. A session with
sign 0 breaks the run. Up-to-down (state +1) and down-to-up (state -1) flips are counted together.

R2, momentum reversal (h = 20). p = C(t)/C(t-20) - 1, f = C(t+20)/C(t) - 1,
thr = 0.5 * sigma20(t) * sqrt(20) with sigma20 the sample standard deviation of the last 20 daily
log returns ending at t (``labels.events.threshold_series``; a daily figure, not annualized).
Event: sign(p) * sign(f) = -1 and abs(f) >= thr. p = 0 is a sample without an event.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from soxl_alert.indicators.slope import LAG, MA, first_run, slope_sign
from soxl_alert.labels.events import LabelScenario, label_end, threshold_series

R1_HORIZON, R1_CONFIRM = 10, 3
R2_HORIZON, R2_PAST, R2_VOL_K, R2_VOL_WINDOW = 20, 20, 0.5, 20


def slope_flip_from_signs(
    s: pd.Series, horizon: int = R1_HORIZON, confirm: int = R1_CONFIRM
) -> pd.DataFrame:
    """R1 from a sign series. Columns: ``y`` (1/0, NaN unknown), ``state`` (= s, NaN undefined),
    ``first`` (sessions to the first session of the first confirmed run, NaN without an event),
    ``t1`` (date of t+horizon)."""
    if confirm < 1 or horizon < confirm:
        raise ValueError("need 1 <= confirm <= horizon")
    opposite = np.column_stack(
        [(s.shift(-j) == -s).to_numpy() for j in range(1, horizon + 1)]
    )  # NaN compares False: an undefined or zero sign never continues a run
    first = first_run(opposite, confirm)
    known = (s.notna() & (s != 0) & s.shift(-horizon).notna()).to_numpy()
    y = np.where(known, (first > 0).astype(float), np.nan)
    return pd.DataFrame(
        {
            "y": y,
            "state": s.astype(float),
            "first": np.where(known & (first > 0), first.astype(float), np.nan),
            "t1": label_end(s.index, horizon),
        },
        index=s.index,
    )


def slope_flip_labels(
    close: pd.Series,
    horizon: int = R1_HORIZON,
    confirm: int = R1_CONFIRM,
    ma: int = MA,
    lag: int = LAG,
) -> pd.DataFrame:
    if close.isna().any():
        raise ValueError("close contains NaN; validate the series first")
    return slope_flip_from_signs(slope_sign(close, ma, lag), horizon, confirm)


def momentum_reversal_labels(
    ohlc: pd.DataFrame,
    horizon: int = R2_HORIZON,
    past: int = R2_PAST,
    vol_k: float = R2_VOL_K,
    vol_window: int = R2_VOL_WINDOW,
) -> pd.DataFrame:
    """R2. Columns: ``y``, ``state`` (sign of the past return), ``threshold``, ``t1``."""
    c = ohlc["close"]
    if c.isna().any():
        raise ValueError("close contains NaN; validate the series first")
    sc = LabelScenario("s4_r2", "close", "vol", vol_k=vol_k, vol_window=vol_window)
    thr = threshold_series(c, sc, horizon)
    p = c / c.shift(past) - 1
    f = c.shift(-horizon) / c - 1
    known = p.notna() & thr.notna() & f.notna()
    event = (np.sign(p) * np.sign(f) == -1) & (f.abs() >= thr)
    return pd.DataFrame(
        {
            "y": event.astype(float).where(known),
            "state": np.sign(p),
            "threshold": thr,
            "t1": label_end(c.index, horizon),
        },
        index=c.index,
    )


def regime_labels(ohlc: pd.DataFrame) -> pd.DataFrame:
    """Wide frame: columns ``r1__{y,state,first,t1}`` and ``r2__{y,state,threshold,t1}``."""
    r1 = slope_flip_labels(ohlc["close"]).add_prefix("r1__")
    r2 = momentum_reversal_labels(ohlc).add_prefix("r2__")
    return pd.concat([r1, r2], axis=1)
