"""Study S4 features and comparators (decision record 31-2, 31-3).

- ``ma_slope``: slopes of SMA5/20/60/200 and their change, gaps between the averages and their
  change, the close's distance to each average, and the slopes of the chart RSI / Signal / %K / %D.
  The chart lines come from ``chart_indicators`` (the user's MTS definitions, unchanged).
- ``mech``: the mechanical flat-price projection for target R1. With every future close set to
  today's close, the 5-session slope of SMA20 on t+1..t+10 is already determined by known closes.
  ``mech_flip`` is the R1 event on that projected path; the margins rank the days for a fixed
  alert rate. This group is the comparator and a companion-run input, never a candidate feature.
- ``simple_rule_scores``: the two simple rules (price beyond SMA20 against the state, recency of
  the opposing RSI divergence flag) as scores for the same alert rule.
- ``r2_null_scores``: the random-walk null for target R2. The R2 threshold scales with the last
  20 sessions' volatility, so even when returns have no memory the event rate depends on known
  quantities (that volatility against the longer-run level, and the sign of the past return).
  The score is the event probability of a driftless random walk; a model that does not beat it
  has learned the threshold arithmetic, not a reversal.

Every value at t uses closes dated t or earlier. Same metadata format as ``features.build``.
``build_features`` (T7, Phase 3-6) is unchanged. This module never imports ``soxl_alert.labels``.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from soxl_alert.features.build import FeatureSpec, _Collector
from soxl_alert.indicators.moving_average import sma
from soxl_alert.indicators.slope import LAG, MA, first_run, slope_basis
from soxl_alert.indicators.suite import chart_indicators

GROUPS = ("ma_slope", "mech")
MECH_FEATURES = (
    "mech_margin",
    "mech_margin_raw",
    "mech_flip",
    "mech_first_flip",
    "mech_slope_now",
    "mech_path_min",
)
S = ("soxl",)
MAS = (5, 20, 60, 200)
STEP = 5  # sessions over which a slope or a change is taken
HORIZON, CONFIRM = 10, 3  # the R1 window and confirmation (decision record 31-1)
VOL_WINDOW = 20
DIV_CAP = 60
R2_HORIZON, R2_PAST, R2_VOL_K = 20, 20, 0.5  # the R2 definition (decision record 31-1)
NULL_WINDOWS = (60, 252)
NULL_SCORES = tuple(f"r2_null_{n}" for n in NULL_WINDOWS)


def daily_sigma(close: pd.Series, window: int = VOL_WINDOW) -> pd.Series:
    """Sample standard deviation of the last ``window`` daily log returns ending at t (the
    volatility of the label module's ``vol`` threshold; not annualized)."""
    return np.log(close).diff().rolling(window, min_periods=window).std(ddof=1)


# ----------------------------------------------------------------------------- ma_slope
def _ma_slope(f: _Collector, d: pd.DataFrame, ind: pd.DataFrame) -> None:
    c = d["close"]
    ma = {n: sma(c, n) for n in MAS}
    for n in MAS:
        slope = ma[n] / ma[n].shift(STEP) - 1
        f.add(
            f"sma{n}_slope_5",
            slope,
            "ma_slope",
            f"SMA{n} 5-session slope",
            f"sma{n}_t/sma{n}_(t-5) - 1",
            "fraction",
            S,
            n + STEP,
        )
        f.add(
            f"sma{n}_slope_chg_5",
            slope - slope.shift(STEP),
            "ma_slope",
            f"5-session change of the SMA{n} 5-session slope (second difference)",
            f"sma{n}_slope_5_t - sma{n}_slope_5_(t-5)",
            "fraction",
            S,
            n + 2 * STEP,
        )
    for a, b in zip(MAS[:-1], MAS[1:], strict=True):
        gap = ma[a] / ma[b] - 1
        f.add(
            f"ma_gap_{a}_{b}",
            gap,
            "ma_slope",
            f"SMA{a} vs SMA{b}",
            f"sma{a}/sma{b} - 1",
            "fraction",
            S,
            b,
        )
        f.add(
            f"ma_gap_{a}_{b}_chg_5",
            gap - gap.shift(STEP),
            "ma_slope",
            f"5-session change of the SMA{a}/SMA{b} gap",
            f"ma_gap_{a}_{b}_t - ma_gap_{a}_{b}_(t-5)",
            "fraction",
            S,
            b + STEP,
        )
    for n in MAS:
        f.add(
            f"px_vs_sma{n}",
            c / ma[n] - 1,
            "ma_slope",
            f"Close vs SMA{n}",
            f"c/sma{n} - 1",
            "fraction",
            S,
            n,
        )
    lines = (
        ("rsi_slope_5", "rsi", "RSI(14) (chart)", 15),
        ("rsi_signal_slope_5", "rsi_signal", "RSI signal EMA(9) (chart)", 23),
        ("sto_k_slope_5", "sto_k", "Sto %K(12,5) (chart)", 16),
        ("sto_d_slope_5", "sto_d", "Sto %D(5) (chart)", 20),
    )
    for name, col, title, need in lines:
        f.add(
            name,
            ind[col] - ind[col].shift(STEP),
            "ma_slope",
            f"5-session change of {title}",
            f"{col}_t - {col}_(t-5)",
            "points",
            S,
            need + STEP,
        )


# ----------------------------------------------------------------------------- mechanical
def projected_basis(
    close: pd.Series, horizon: int = HORIZON, ma: int = MA, lag: int = LAG
) -> pd.DataFrame:
    """Column j (1..horizon): the slope basis B of session t+j when every close after t equals
    C(t). The subtracted closes are dated t+j-ma or earlier, so they are known for j <= ma. The
    terms are added in the order ``indicators.slope.slope_basis`` uses, so the values equal that
    function applied to the literally flat path."""
    if horizon > ma:
        raise ValueError("the projection needs horizon <= ma")
    out = {}
    for j in range(1, horizon + 1):
        head = close.shift(0)
        tail = close.shift(ma - j)
        for i in range(1, lag):
            head = head + close.shift(max(i - j, 0))
            tail = tail + close.shift(ma - j + i)
        out[j] = head - tail
    return pd.DataFrame(out, index=close.index)


def _projection(close: pd.Series):
    """Shared by ``projected_flip`` and the ``mech`` group: the slope basis, its sign, the
    projected basis and the first projected run start (0 = none)."""
    b = slope_basis(close)
    s = np.sign(b)
    proj = projected_basis(close)
    sv = s.to_numpy()[:, None]
    against = -sv * proj.to_numpy()  # > 0 where the projected sign is the opposite of s(t)
    opposite = np.sign(proj.to_numpy()) == -sv
    first = first_run(np.where(np.isnan(against), False, opposite), CONFIRM)
    return b, s, proj, against, first


def projected_flip(close: pd.Series) -> pd.DataFrame:
    """``state`` = s(t) (NaN undefined) and ``first`` = the session t+n on which the projected
    3-session run of the opposite sign starts (n in 1..8; 0 = none; NaN where s(t) is 0 or
    undefined). The values of the S4 features ``mech_flip`` / ``mech_first_flip``; used by the
    live briefing's arithmetic line (decision record 32)."""
    _, s, _, _, first = _projection(close)
    defined = (s.notna() & (s != 0)).to_numpy()
    return pd.DataFrame(
        {"state": s.astype(float), "first": np.where(defined, first.astype(float), np.nan)},
        index=close.index,
    )


def _mech(f: _Collector, d: pd.DataFrame) -> None:
    c = d["close"]
    b, s, proj, against, first = _projection(c)
    sigma = daily_sigma(c)
    sigma = sigma.where(sigma > 0)
    defined = (s.notna() & (s != 0)).to_numpy()
    sv = s.to_numpy()[:, None]
    runs = np.stack(
        [against[:, u : u + CONFIRM].min(axis=1) for u in range(HORIZON - CONFIRM + 1)], axis=1
    )
    scale = 20 * c.to_numpy()
    margin_raw = np.where(defined, runs.max(axis=1) / scale, np.nan)
    sg = sigma.to_numpy()
    idx = c.index

    def col(values):
        return pd.Series(np.where(defined, values, np.nan), index=idx)

    f.add(
        "mech_margin",
        col(margin_raw / sg),
        "mech",
        "Flat-price projection: largest margin by which the opposite slope sign holds for 3 "
        "consecutive sessions within t+1..t+10, in units of daily volatility",
        "max_u min_k(-s_t*Bhat_(u+k)) / (20*c_t*sigma20_t)",
        "daily sigmas",
        S,
        25,
    )
    f.add(
        "mech_margin_raw",
        col(margin_raw),
        "mech",
        "The same margin as a fraction of the close (not volatility-scaled)",
        "max_u min_k(-s_t*Bhat_(u+k)) / (20*c_t)",
        "fraction",
        S,
        25,
    )
    f.add(
        "mech_flip",
        col((first > 0).astype(float)),
        "mech",
        "Mechanical forecast: the R1 event holds on the flat-price projected path",
        "1[some u in t+1..t+8: sign(Bhat_u..u+2) = -s_t]",
        "0/1",
        S,
        25,
    )
    f.add(
        "mech_first_flip",
        col(np.where(first > 0, first, HORIZON + 1).astype(float)),
        "mech",
        "Sessions to the first session of the projected 3-session run (11 when none)",
        "first u with sign(Bhat_u..u+2) = -s_t",
        "sessions",
        S,
        25,
    )
    f.add(
        "mech_slope_now",
        col(sv[:, 0] * b.to_numpy() / (scale * sg)),
        "mech",
        "Distance of today's slope from zero, in units of daily volatility",
        "s_t*B_t / (20*c_t*sigma20_t)",
        "daily sigmas",
        S,
        25,
    )
    f.add(
        "mech_path_min",
        col(-against.max(axis=1) / (scale * sg)),
        "mech",
        "Lowest projected slope level against today's sign within t+1..t+10",
        "min_u s_t*Bhat_u / (20*c_t*sigma20_t)",
        "daily sigmas",
        S,
        25,
    )


def build_regime_features(
    ohlcv: pd.DataFrame, chart: dict | None = None
) -> tuple[pd.DataFrame, list[FeatureSpec]]:
    ind = chart_indicators(ohlcv, chart, warmup_sessions=0)
    f = _Collector(ohlcv.index)
    _ma_slope(f, ohlcv, ind)
    _mech(f, ohlcv)
    return f.frame, f.specs


# ----------------------------------------------------------------------------- simple rules
def _sessions_since(flag: pd.Series, cap: int) -> pd.Series:
    """Sessions since the latest flag (0 today), cap + 1 when none within ``cap`` sessions; NaN
    until ``cap + 1`` consecutive defined flags exist."""

    def last(w):
        hit = np.flatnonzero(w == 1)
        return float(len(w) - 1 - hit[-1]) if len(hit) else float(cap + 1)

    return flag.rolling(cap + 1, min_periods=cap + 1).apply(last, raw=True)


def simple_rule_scores(
    close: pd.Series,
    bear_div: pd.Series,
    bull_div: pd.Series,
    state: pd.Series | None = None,
    cap: int = DIV_CAP,
) -> pd.DataFrame:
    """Scores of the two simple rules. ``state``: +1 / -1 (0 or NaN: no score); default the slope
    sign s(t) of target R1, for R2 pass the sign of the past 20-session return.

    - ``rule_cross`` = -state * (C/SMA20 - 1): how far the close is beyond SMA20 against the state.
    - ``rule_div`` = minus the sessions since the latest opposing divergence flag (state +1 reads
      ``bear_div``, state -1 ``bull_div``), -(cap + 1) when none within ``cap`` sessions.
    """
    if state is None:
        state = np.sign(slope_basis(close))
    st = state.where(state != 0)
    cross = -st * (close / sma(close, MA) - 1)
    since = pd.Series(
        np.where(st > 0, _sessions_since(bear_div, cap), _sessions_since(bull_div, cap)),
        index=close.index,
    ).where(st.notna())
    return pd.DataFrame({"rule_cross": cross, "rule_div": -since}, index=close.index)


# ----------------------------------------------------------------------------- R2 random-walk null
def _norm_cdf(x: pd.Series) -> pd.Series:
    erf = np.frompyfunc(math.erf, 1, 1)
    return 0.5 * (1 + erf(x / math.sqrt(2)).astype(float))


def r2_null_scores(
    close: pd.Series,
    state: pd.Series | None = None,
    windows: tuple[int, ...] = NULL_WINDOWS,
) -> pd.DataFrame:
    """``r2_null_{n}``: the probability of the R2 event at t if the next 20 sessions were a
    driftless random walk with the daily volatility of the last ``n`` sessions.

    thr = 0.5 * sigma20(t) * sqrt(20) is the label's threshold. After a rise (state +1) the event
    needs a 20-session return <= -thr: P = Phi(ln(1 - thr) / (sigma_n * sqrt(20))). After a fall
    (state -1) it needs >= +thr: P = 1 - Phi(ln(1 + thr) / (sigma_n * sqrt(20))). ``state``
    defaults to the sign of the past 20-session return; 0 or NaN gives no score."""
    if state is None:
        state = np.sign(close / close.shift(R2_PAST) - 1)
    st = state.where(state != 0)
    thr = R2_VOL_K * daily_sigma(close, VOL_WINDOW) * math.sqrt(R2_HORIZON)
    out = {}
    for n in windows:
        scale = daily_sigma(close, n) * math.sqrt(R2_HORIZON)
        scale = scale.where(scale > 0)
        fall = _norm_cdf(np.log((1 - thr).clip(lower=1e-300)) / scale)  # thr >= 1: probability 0
        rise = 1 - _norm_cdf(np.log(1 + thr) / scale)
        score = pd.Series(np.where(st > 0, fall, rise), index=close.index)
        out[f"r2_null_{n}"] = score.where(st.notna() & thr.notna() & scale.notna())
    return pd.DataFrame(out, index=close.index)
