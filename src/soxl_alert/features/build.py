"""Feature generation with per-feature metadata (description, formula, unit, sources, lookback).

Rules (plan section 3):
- A feature for session t uses bars dated t or earlier only, from sources whose ``available_at``
  for those bars is at or before the decision time of t (default 18:00 America/New_York).
  ``availability_violations`` checks this row by row.
- Auxiliary series are aligned to SOXL's sessions by date; nothing is forward-filled. A session
  missing from an auxiliary series leaves its features NaN.
- Feature groups whose data is unavailable or known to be biased are disabled with an explicit
  diagnostic instead of being silently filled.
- This module never imports ``soxl_alert.labels``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from soxl_alert.data import calendar
from soxl_alert.indicators.moving_average import sma
from soxl_alert.indicators.suite import chart_indicators


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    group: str
    description: str
    formula: str
    unit: str
    sources: tuple[str, ...]
    lookback: int  # bars of history the value needs (including t)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["sources"] = list(self.sources)
        return d


@dataclass(frozen=True)
class DisabledGroup:
    group: str
    reason: str


def streak(cond: pd.Series) -> pd.Series:
    """Consecutive sessions (ending at t) on which ``cond`` held; 0 when it does not hold."""
    c = cond.fillna(False).astype(bool)
    run_id = (~c).cumsum()
    return c.groupby(run_id).cumsum().astype(float)


def cross(a: pd.Series, b: pd.Series) -> pd.Series:
    """+1 if a crossed above b at t, -1 if below, 0 otherwise (NaN while undefined)."""
    above = (a > b).astype(float).where(a.notna() & b.notna())
    return above.diff()


def pct_rank(x: pd.Series, window: int) -> pd.Series:
    """Share of the last ``window`` values (including t) that are <= the value at t."""
    return x.rolling(window, min_periods=window).apply(lambda w: (w <= w[-1]).mean(), raw=True)


class _Collector:
    def __init__(self, index: pd.DatetimeIndex):
        self.frame = pd.DataFrame(index=index)
        self.specs: list[FeatureSpec] = []

    def add(self, name, values, group, description, formula, unit, sources, lookback):
        if name in self.frame:
            raise ValueError(f"duplicate feature {name}")
        self.frame[name] = pd.Series(values, index=self.frame.index).astype(float)
        self.specs.append(
            FeatureSpec(name, group, description, formula, unit, tuple(sources), int(lookback))
        )


def _chart_group(f: _Collector, d: pd.DataFrame, ind: pd.DataFrame) -> None:
    S = ("soxl",)
    c = d["close"]
    rsi, sig = ind["rsi"], ind["rsi_signal"]
    f.add(
        "rsi",
        rsi,
        "rsi",
        "RSI(14), Cutler (chart)",
        "100-100/(1+SMA14(U)/SMA14(D))",
        "points",
        S,
        15,
    )
    for n in (1, 3, 5):
        f.add(
            f"rsi_chg_{n}",
            rsi - rsi.shift(n),
            "rsi",
            f"RSI change over {n} sessions",
            f"rsi_t - rsi_(t-{n})",
            "points",
            S,
            15 + n,
        )
    f.add(
        "rsi_minus_signal",
        rsi - sig,
        "rsi",
        "RSI minus its EMA(9) signal",
        "rsi - ema9(rsi)",
        "points",
        S,
        23,
    )
    f.add(
        "rsi_cross_signal",
        cross(rsi, sig),
        "rsi",
        "RSI crossed its signal today",
        "+1 up-cross, -1 down-cross, 0 none",
        "event",
        S,
        24,
    )
    f.add(
        "rsi_ob_days",
        streak(rsi > 70),
        "rsi",
        "Consecutive sessions with RSI > 70",
        "streak(rsi>70)",
        "sessions",
        S,
        15,
    )
    f.add(
        "rsi_os_days",
        streak(rsi < 30),
        "rsi",
        "Consecutive sessions with RSI < 30",
        "streak(rsi<30)",
        "sessions",
        S,
        15,
    )
    hi20 = c >= c.rolling(20, min_periods=20).max()
    lo20 = c <= c.rolling(20, min_periods=20).min()
    prior_rsi_max = rsi.shift(1).rolling(19, min_periods=19).max()
    prior_rsi_min = rsi.shift(1).rolling(19, min_periods=19).min()
    f.add(
        "bear_div_20",
        (hi20 & (rsi < prior_rsi_max)).astype(float).where(prior_rsi_max.notna()),
        "rsi",
        "Bearish divergence candidate: close at 20-session high, RSI below its prior "
        "19-session high",
        "1[c_t=max20(c)] * 1[rsi_t<max(rsi_(t-19..t-1))]",
        "flag",
        S,
        34,
    )
    f.add(
        "bull_div_20",
        (lo20 & (rsi > prior_rsi_min)).astype(float).where(prior_rsi_min.notna()),
        "rsi",
        "Bullish divergence candidate: close at 20-session low, RSI above its prior 19-session low",
        "1[c_t=min20(c)] * 1[rsi_t>min(rsi_(t-19..t-1))]",
        "flag",
        S,
        34,
    )

    k, dd = ind["sto_k"], ind["sto_d"]
    f.add(
        "sto_k",
        k,
        "stochastic",
        "Sto %K(12,5): EMA5 of fast %K(12) (chart)",
        "ema5(100*(c-LL12)/(HH12-LL12))",
        "points",
        S,
        16,
    )
    f.add(
        "sto_d", dd, "stochastic", "Sto %D(5): EMA5 of %K (chart)", "ema5(sto_k)", "points", S, 20
    )
    f.add("sto_k_minus_d", k - dd, "stochastic", "%K minus %D", "sto_k - sto_d", "points", S, 20)
    f.add(
        "sto_cross",
        cross(k, dd),
        "stochastic",
        "%K crossed %D today",
        "+1 up-cross, -1 down-cross, 0 none",
        "event",
        S,
        21,
    )
    f.add(
        "sto_k_chg_3",
        k - k.shift(3),
        "stochastic",
        "%K change over 3 sessions",
        "k_t - k_(t-3)",
        "points",
        S,
        19,
    )
    f.add(
        "sto_ob_days",
        streak(k > 80),
        "stochastic",
        "Consecutive sessions with %K > 80",
        "streak(k>80)",
        "sessions",
        S,
        16,
    )
    f.add(
        "sto_os_days",
        streak(k < 20),
        "stochastic",
        "Consecutive sessions with %K < 20",
        "streak(k<20)",
        "sessions",
        S,
        16,
    )

    up, ce, lo = ind["e_upper"], ind["e_center"], ind["e_lower"]
    f.add(
        "dist_e_upper", c / up - 1, "bands", "Close vs E_상한", "c/e_upper - 1", "fraction", S, 20
    )
    f.add(
        "dist_e_center",
        c / ce - 1,
        "bands",
        "Close vs E_중심 (= MA20)",
        "c/e_center - 1",
        "fraction",
        S,
        20,
    )
    f.add(
        "dist_e_lower", c / lo - 1, "bands", "Close vs E_하한", "c/e_lower - 1", "fraction", S, 20
    )
    f.add(
        "e_center_slope_1",
        ce / ce.shift(1) - 1,
        "bands",
        "E_중심 1-session slope",
        "center_t/center_(t-1) - 1",
        "fraction",
        S,
        21,
    )
    f.add(
        "e_center_slope_5",
        ce / ce.shift(5) - 1,
        "bands",
        "E_중심 5-session slope",
        "center_t/center_(t-5) - 1",
        "fraction",
        S,
        25,
    )
    above, below = c > up, c < lo
    f.add(
        "above_e_upper_days",
        streak(above).where(up.notna()),
        "bands",
        "Consecutive closes above E_상한",
        "streak(c>e_upper)",
        "sessions",
        S,
        20,
    )
    f.add(
        "below_e_lower_days",
        streak(below).where(lo.notna()),
        "bands",
        "Consecutive closes below E_하한",
        "streak(c<e_lower)",
        "sessions",
        S,
        20,
    )
    f.add(
        "cross_e_upper",
        cross(c, up),
        "bands",
        "Close crossed E_상한 today",
        "+1 up-cross, -1 down-cross, 0 none",
        "event",
        S,
        21,
    )
    f.add(
        "cross_e_lower",
        cross(c, lo),
        "bands",
        "Close crossed E_하한 today",
        "+1 up-cross, -1 down-cross, 0 none",
        "event",
        S,
        21,
    )
    f.add(
        "ma5_vs_ma20",
        ind["ma_5"] / ind["ma_20"] - 1,
        "bands",
        "MA5 vs MA20 (chart lines)",
        "sma5/sma20 - 1",
        "fraction",
        S,
        20,
    )
    f.add(
        "close_vs_ma5", c / ind["ma_5"] - 1, "bands", "Close vs MA5", "c/sma5 - 1", "fraction", S, 5
    )


def _price_group(f: _Collector, d: pd.DataFrame) -> None:
    S = ("soxl",)
    o, h, lo, c = d["open"], d["high"], d["low"], d["close"]
    for n in (1, 3, 5, 10, 20):
        f.add(
            f"ret_{n}",
            c / c.shift(n) - 1,
            "price",
            f"Close-to-close return over {n} sessions",
            f"c_t/c_(t-{n}) - 1",
            "fraction",
            S,
            n + 1,
        )
    for lag in (1, 2):
        f.add(
            f"ret_1_lag{lag}",
            (c / c.shift(1) - 1).shift(lag),
            "price",
            f"1-session return {lag} session(s) earlier",
            f"ret_1_(t-{lag})",
            "fraction",
            S,
            2 + lag,
        )
    prev = c.shift(1)
    f.add("gap", o / prev - 1, "price", "Opening gap", "o_t/c_(t-1) - 1", "fraction", S, 2)
    f.add(
        "intraday_ret", c / o - 1, "price", "Open-to-close return", "c_t/o_t - 1", "fraction", S, 1
    )
    f.add(
        "range",
        (h - lo) / c,
        "price",
        "High-low range relative to close",
        "(h-l)/c",
        "fraction",
        S,
        1,
    )
    rng = (h - lo).where(h > lo)
    f.add(
        "clv",
        ((c - lo) - (h - c)) / rng,
        "price",
        "Close location value within the day's range",
        "((c-l)-(h-c))/(h-l)",
        "-1..1",
        S,
        1,
    )
    tr = pd.concat([h - lo, (h - prev).abs(), (lo - prev).abs()], axis=1).max(axis=1)
    tr = tr.where(prev.notna())
    f.add(
        "atr14_pct",
        sma(tr, 14) / c,
        "volatility",
        "ATR(14) / close; ATR = SMA14 of true range",
        "sma14(max(h-l,|h-c_(t-1)|,|l-c_(t-1)|))/c",
        "fraction",
        S,
        15,
    )
    lr = np.log(c).diff()
    rv20 = lr.rolling(20, min_periods=20).std() * np.sqrt(252)
    rv60 = lr.rolling(60, min_periods=60).std() * np.sqrt(252)
    f.add(
        "rv_20",
        rv20,
        "volatility",
        "Realized volatility, 20 sessions, annualized",
        "std(log ret, 20)*sqrt(252)",
        "annualized fraction",
        S,
        21,
    )
    f.add(
        "rv_60",
        rv60,
        "volatility",
        "Realized volatility, 60 sessions, annualized",
        "std(log ret, 60)*sqrt(252)",
        "annualized fraction",
        S,
        61,
    )
    f.add(
        "rv_ratio",
        rv20 / rv60,
        "volatility",
        "Short vs long realized volatility",
        "rv_20/rv_60",
        "ratio",
        S,
        61,
    )
    f.add(
        "rv_20_rank_252",
        pct_rank(rv20, 252),
        "volatility",
        "Percentile of rv_20 within the last 252 sessions (incl. t)",
        "rank(rv_20, 252)",
        "0..1",
        S,
        272,
    )
    f.add(
        "drawdown_252",
        c / c.rolling(252, min_periods=252).max() - 1,
        "price",
        "Close vs 252-session high close",
        "c/max252(c) - 1",
        "fraction",
        S,
        252,
    )
    f.add(
        "rise_252",
        c / c.rolling(252, min_periods=252).min() - 1,
        "price",
        "Close vs 252-session low close",
        "c/min252(c) - 1",
        "fraction",
        S,
        252,
    )
    f.add(
        "close_vs_ma200",
        c / sma(c, 200) - 1,
        "price",
        "Close vs 200-session SMA",
        "c/sma200 - 1",
        "fraction",
        S,
        200,
    )


def _volume_group(f: _Collector, d: pd.DataFrame, ind: pd.DataFrame) -> None:
    S = ("soxl",)
    c, v = d["close"], d["volume"]
    vr20 = ind["volume_ratio_20"]
    f.add(
        "vol_ratio_5",
        ind["volume_ratio_5"],
        "volume",
        "Volume / 5-session mean (incl. t)",
        "v_t/sma5(v)",
        "ratio",
        S,
        5,
    )
    f.add(
        "vol_ratio_20",
        vr20,
        "volume",
        "Volume / 20-session mean (incl. t)",
        "v_t/sma20(v)",
        "ratio",
        S,
        20,
    )
    sign = np.sign(c - c.shift(1))
    f.add(
        "signed_vol_20",
        sign * vr20,
        "volume",
        "Volume ratio signed by the day's direction",
        "sign(c_t-c_(t-1)) * vol_ratio_20",
        "ratio",
        S,
        21,
    )
    h, lo = d["high"], d["low"]
    clv = (((c - lo) - (h - c)) / (h - lo).where(h > lo)).fillna(0.0)
    f.add(
        "clv_vol_20",
        clv * vr20,
        "volume",
        "Close location value times volume ratio",
        "clv * vol_ratio_20",
        "ratio",
        S,
        20,
    )
    obv = (sign.fillna(0) * v).cumsum()
    f.add(
        "obv_chg_10",
        (obv - obv.shift(10)) / sma(v, 20),
        "volume",
        "On-balance volume change over 10 sessions / 20-session mean volume",
        "(obv_t-obv_(t-10))/sma20(v)",
        "ratio",
        S,
        21,
    )


def _sessions_only(frame: pd.DataFrame) -> pd.DataFrame:
    """Drop rows dated on NYSE closures (e.g. VIX values on US holidays)."""
    keep = [calendar.is_session(d.date()) for d in frame.index]
    return frame.loc[keep]


def _market_group(f: _Collector, soxl: pd.DataFrame, aux: dict[str, pd.DataFrame]) -> None:
    """Each auxiliary series is computed on its own NYSE sessions (so its history before SOXL's
    first bar counts), then aligned to SOXL's dates without forward filling."""
    idx = soxl.index
    own = {k: _sessions_only(v) for k, v in aux.items()}
    for sym in ("soxx", "qqq", "spy"):
        if sym not in own:
            continue
        c = own[sym]["close"]
        src = (sym,)

        def put(name, values, desc, formula, unit, lookback, src=src):
            f.add(name, values.reindex(idx), "market", desc, formula, unit, src, lookback)

        for n in (1, 5, 20):
            put(
                f"{sym}_ret_{n}",
                c / c.shift(n) - 1,
                f"{sym.upper()} {n}-session return",
                f"c_t/c_(t-{n}) - 1",
                "fraction",
                n + 1,
            )
        put(
            f"{sym}_vs_ma50",
            c / sma(c, 50) - 1,
            f"{sym.upper()} vs its 50-session SMA",
            "c/sma50 - 1",
            "fraction",
            50,
        )
        put(
            f"{sym}_vs_ma200",
            c / sma(c, 200) - 1,
            f"{sym.upper()} vs its 200-session SMA",
            "c/sma200 - 1",
            "fraction",
            200,
        )
    if "soxx" in own:
        sx_own = own["soxx"]["close"]
        lr = np.log(sx_own).diff()
        f.add(
            "soxx_rv_20",
            (lr.rolling(20, min_periods=20).std() * np.sqrt(252)).reindex(idx),
            "market",
            "SOXX 20-session realized volatility, annualized",
            "std(log ret,20)*sqrt(252)",
            "annualized fraction",
            ("soxx",),
            21,
        )
        sx = sx_own.reindex(idx)
        sl = soxl["close"]
        f.add(
            "soxl_vs_3x_soxx_5",
            (sl / sl.shift(5) - 1) - 3 * (sx / sx.shift(5) - 1),
            "market",
            "SOXL 5-session return minus 3x SOXX's (leverage decay / tracking)",
            "ret5(soxl) - 3*ret5(soxx)",
            "fraction",
            ("soxl", "soxx"),
            6,
        )
        if "qqq" in own:
            q = own["qqq"]["close"]
            rel = (sx_own / sx_own.shift(20)) / (q / q.shift(20)) - 1
            f.add(
                "soxx_rel_qqq_20",
                rel.reindex(idx),
                "market",
                "SOXX relative strength vs QQQ over 20 sessions",
                "(soxx_t/soxx_(t-20))/(qqq_t/qqq_(t-20)) - 1",
                "fraction",
                ("soxx", "qqq"),
                21,
            )
    if "vix" in own:
        vx = own["vix"]["close"]
        for name, values, desc, formula, unit, lb in (
            ("vix", vx, "VIX close", "vix_t", "index points", 1),
            (
                "vix_chg_1",
                vx / vx.shift(1) - 1,
                "VIX 1-session change",
                "vix_t/vix_(t-1)-1",
                "fraction",
                2,
            ),
            (
                "vix_chg_5",
                vx / vx.shift(5) - 1,
                "VIX 5-session change",
                "vix_t/vix_(t-5)-1",
                "fraction",
                6,
            ),
            (
                "vix_rank_252",
                pct_rank(vx, 252),
                "VIX percentile within 252 sessions",
                "rank(vix, 252)",
                "0..1",
                252,
            ),
        ):
            f.add(name, values.reindex(idx), "market", desc, formula, unit, ("vix",), lb)


def build_features(
    soxl: pd.DataFrame,
    aux: dict[str, pd.DataFrame] | None = None,
    chart: dict | None = None,
) -> tuple[pd.DataFrame, list[FeatureSpec], list[DisabledGroup]]:
    """Features for every SOXL session. ``soxl`` needs open/high/low/close/volume."""
    aux = aux or {}
    ind = chart_indicators(soxl, chart, warmup_sessions=0)
    f = _Collector(soxl.index)
    _chart_group(f, soxl, ind)
    _price_group(f, soxl)
    _volume_group(f, soxl, ind)
    _market_group(f, soxl, aux)
    disabled = [
        DisabledGroup(
            "semiconductor_breadth",
            "The SOXL_Alert store lacks delisted former constituents (CCMP, IPHI, MXIM, XLNX) and "
            "has no point-in-time membership before its holdings snapshots, so breadth would carry "
            "survivorship bias. Disabled until point-in-time membership is available.",
        )
    ]
    for sym in ("soxx", "qqq", "spy", "vix"):
        if sym not in aux:
            disabled.append(DisabledGroup(f"market:{sym}", f"{sym.upper()} series not supplied"))
    return f.frame, f.specs, disabled


def decision_times(index: pd.DatetimeIndex, decision_time_et: str) -> pd.DatetimeIndex:
    hh, mm = (int(x) for x in decision_time_et.split(":"))
    local = pd.DatetimeIndex(index).tz_localize("America/New_York")
    return (local + pd.Timedelta(hours=hh, minutes=mm)).tz_convert("UTC")


def availability_violations(
    index: pd.DatetimeIndex,
    available_at: dict[str, pd.Series],
    specs: list[FeatureSpec],
    decision_time_et: str = "18:00",
) -> pd.DataFrame:
    """Rows where a source bar dated t became available after the decision time of t.

    Features only read bars dated t or earlier, and a source's availability is monotone in the
    bar date, so checking the bar dated t covers every bar the feature reads. Sources without
    ``available_at`` metadata are reported as unchecked (``available_at`` NaT).
    """
    decide = pd.Series(decision_times(index, decision_time_et), index=index)
    rows = []
    for src in sorted({s for sp in specs for s in sp.sources}):
        avail = available_at.get(src)
        if avail is None:
            rows.append(
                {
                    "source": src,
                    "date": None,
                    "available_at": None,
                    "decision": None,
                    "issue": "no available_at metadata",
                }
            )
            continue
        a = avail.reindex(index)
        late = a > decide
        for d in index[late.fillna(False).to_numpy()]:
            rows.append(
                {
                    "source": src,
                    "date": d,
                    "available_at": a[d],
                    "decision": decide[d],
                    "issue": "available after decision time",
                }
            )
    return pd.DataFrame(rows, columns=["source", "date", "available_at", "decision", "issue"])
