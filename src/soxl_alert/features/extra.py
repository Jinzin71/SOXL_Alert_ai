"""Study S3 indicator groups (decision record 25): squeeze, ohlc_vol, trend_strength, money_flow.

Built from SOXL daily OHLCV only, with the metadata format of ``features.build`` (description,
formula, unit, sources, lookback). Every window needs its full length (NaN before). These are NOT
the user's MTS chart indicators (``indicators.suite``); the chart definitions and the vendor-chart
test are untouched. Used only by study S3; ``build_features`` (T7, Phase 3-6) is unchanged.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from soxl_alert.features.build import FeatureSpec, _Collector, pct_rank
from soxl_alert.indicators.moving_average import ema, sma
from soxl_alert.indicators.price_bands import BollingerBand

GROUPS = ("squeeze", "ohlc_vol", "trend_strength", "money_flow")
S = ("soxl",)
ANN = math.sqrt(252)


def _tr(h, lo, c):
    prev = c.shift(1)
    tr = pd.concat([h - lo, (h - prev).abs(), (lo - prev).abs()], axis=1).max(axis=1)
    return tr.where(prev.notna())


def _wilder(x: pd.Series, n: int) -> pd.Series:
    """Wilder smoothing (alpha 1/n), seeded with the mean of the first n values; a missing value
    later carries the previous level (e.g. DX when +DI + -DI = 0)."""
    v = x.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    valid = np.flatnonzero(~np.isnan(v))
    if len(valid) < n:
        return pd.Series(out, index=x.index)
    start = valid[0]
    if np.isnan(v[start : start + n]).any():
        return pd.Series(out, index=x.index)
    out[start + n - 1] = v[start : start + n].mean()
    for i in range(start + n, len(v)):
        out[i] = out[i - 1] + (v[i] - out[i - 1]) / n if not np.isnan(v[i]) else out[i - 1]
    return pd.Series(out, index=x.index)


def _run_length(flag: pd.Series) -> pd.Series:
    f = flag.fillna(False).astype(bool).to_numpy()
    out = np.zeros(len(f))
    for i, on in enumerate(f):
        out[i] = out[i - 1] + 1 if (on and i > 0) else (1 if on else 0)
    s = pd.Series(out, index=flag.index)
    return s.where(flag.notna())


def _squeeze(f: _Collector, d: pd.DataFrame) -> None:
    h, lo, c = d["high"], d["low"], d["close"]
    bb = BollingerBand(period=20, k=2.0).compute(d)
    width = (bb["upper"] - bb["lower"]) / bb["center"]
    f.add(
        "bb_width_20",
        width,
        "squeeze",
        "Bollinger(20, 2 sigma) band width / middle",
        "(upper-lower)/sma20",
        "fraction",
        S,
        20,
    )
    f.add(
        "bb_width_rank_252",
        pct_rank(width, 252),
        "squeeze",
        "Percentile of bb_width_20 within the last 252 sessions (incl. t)",
        "rank(bb_width_20, 252)",
        "0..1",
        S,
        271,
    )
    f.add(
        "bb_pctb",
        (c - bb["lower"]) / (bb["upper"] - bb["lower"]),
        "squeeze",
        "Bollinger %B",
        "(c-lower)/(upper-lower)",
        "ratio",
        S,
        20,
    )
    tr = _tr(h, lo, c)
    kc_mid, kc_w = ema(c, 20), 1.5 * sma(tr, 20)
    known = bb["upper"].notna() & kc_mid.notna() & kc_w.notna()
    on = ((bb["upper"] < kc_mid + kc_w) & (bb["lower"] > kc_mid - kc_w)).astype(float)
    on = on.where(known)
    f.add(
        "squeeze_on",
        on,
        "squeeze",
        "Bollinger(20, 2 sigma) inside Keltner(EMA20, 1.5 x SMA20 true range)",
        "bb_up<kc_up and bb_lo>kc_lo",
        "0/1",
        S,
        21,
    )
    f.add(
        "squeeze_days",
        _run_length(on.astype("boolean")),
        "squeeze",
        "Consecutive squeeze_on sessions up to t (0 when off)",
        "run length of squeeze_on",
        "sessions",
        S,
        21,
    )
    rng = h - lo
    f.add(
        "nr7",
        (rng <= rng.rolling(7, min_periods=7).min())
        .astype(float)
        .where(rng.rolling(7, min_periods=7).min().notna()),
        "squeeze",
        "Narrowest range of the last 7 sessions (incl. t)",
        "h-l == min7(h-l)",
        "0/1",
        S,
        7,
    )
    inside = ((h <= h.shift(1)) & (lo >= lo.shift(1))).astype(float).where(h.shift(1).notna())
    f.add("inside_bar", inside, "squeeze", "Inside bar", "h<=h_(t-1) and l>=l_(t-1)", "0/1", S, 2)


def _est(d: pd.DataFrame, n: int) -> dict[str, pd.Series]:
    o, h, lo, c = d["open"], d["high"], d["low"], d["close"]
    hl = np.log(h / lo)
    co = np.log(c / o)
    park = np.sqrt((hl**2).rolling(n, min_periods=n).mean() / (4 * math.log(2))) * ANN
    gk_var = (0.5 * hl**2 - (2 * math.log(2) - 1) * co**2).rolling(n, min_periods=n).mean()
    gk = np.sqrt(gk_var.clip(lower=0)) * ANN
    oo = np.log(o / c.shift(1))
    rs = np.log(h / c) * np.log(h / o) + np.log(lo / c) * np.log(lo / o)
    k = 0.34 / (1.34 + (n + 1) / (n - 1))
    yz_var = (
        oo.rolling(n, min_periods=n).var(ddof=1)
        + k * co.rolling(n, min_periods=n).var(ddof=1)
        + (1 - k) * rs.rolling(n, min_periods=n).mean()
    )
    yz = np.sqrt(yz_var.clip(lower=0)) * ANN
    return {"park": park, "gk": gk, "yz": yz}


def _ohlc_vol(f: _Collector, d: pd.DataFrame) -> None:
    e20, e60 = _est(d, 20), _est(d, 60)
    names = {"park": "Parkinson", "gk": "Garman-Klass", "yz": "Yang-Zhang"}
    look = {"park": 20, "gk": 20, "yz": 21}
    for k, title in names.items():
        f.add(
            f"{k}_20",
            e20[k],
            "ohlc_vol",
            f"{title} volatility, 20 sessions, annualized",
            f"{title}(20)*sqrt(252)",
            "annualized fraction",
            S,
            look[k],
        )
        f.add(
            f"{k}_ratio_60",
            e20[k] / e60[k],
            "ohlc_vol",
            f"{title} 20-session vs 60-session volatility",
            f"{k}_20/{k}_60",
            "ratio",
            S,
            look[k] + 40,
        )
        f.add(
            f"{k}_rank_252",
            pct_rank(e20[k], 252),
            "ohlc_vol",
            f"Percentile of {k}_20 within the last 252 sessions (incl. t)",
            f"rank({k}_20, 252)",
            "0..1",
            S,
            look[k] + 251,
        )


def _trend_strength(f: _Collector, d: pd.DataFrame) -> None:
    h, lo, c = d["high"], d["low"], d["close"]
    up, down = h.diff(), -lo.diff()
    pdm = up.where((up > down) & (up > 0), 0.0).where(up.notna())
    mdm = down.where((down > up) & (down > 0), 0.0).where(down.notna())
    tr = _tr(h, lo, c)
    atr, sp, sm = _wilder(tr, 14), _wilder(pdm, 14), _wilder(mdm, 14)
    pdi, mdi = 100 * sp / atr, 100 * sm / atr
    dx = (100 * (pdi - mdi).abs() / (pdi + mdi)).where((pdi + mdi) > 0)
    f.add(
        "adx_14",
        _wilder(dx, 14),
        "trend_strength",
        "ADX(14), Wilder smoothing of +DM, -DM, TR and DX",
        "wilder14(DX)",
        "0..100",
        S,
        28,
    )
    f.add(
        "di_diff_14",
        pdi - mdi,
        "trend_strength",
        "+DI(14) minus -DI(14) (Wilder)",
        "+DI - (-DI)",
        "points",
        S,
        15,
    )
    macd = ema(c, 12) - ema(c, 26)
    hist = (macd - ema(macd, 9)) / c
    f.add(
        "macd_hist_pct",
        hist,
        "trend_strength",
        "MACD(12, 26, 9) histogram / close",
        "(ema12-ema26-ema9(ema12-ema26))/c",
        "fraction",
        S,
        34,
    )
    f.add(
        "macd_hist_chg_5",
        hist - hist.shift(5),
        "trend_strength",
        "5-session change of macd_hist_pct",
        "macd_hist_pct_t - macd_hist_pct_(t-5)",
        "fraction",
        S,
        39,
    )


def _money_flow(f: _Collector, d: pd.DataFrame) -> None:
    h, lo, c, v = d["high"], d["low"], d["close"], d["volume"]
    tp = (h + lo + c) / 3
    flow = tp * v
    dtp = tp.diff()
    pos = flow.where(dtp > 0, 0.0).where(dtp.notna())
    neg = flow.where(dtp < 0, 0.0).where(dtp.notna())
    ps, ns = pos.rolling(14, min_periods=14).sum(), neg.rolling(14, min_periods=14).sum()
    mfi = (100 - 100 / (1 + ps / ns)).where(ns > 0, 100.0).where(ps.notna() & ns.notna())
    f.add(
        "mfi_14",
        mfi,
        "money_flow",
        "Money Flow Index(14), typical price (h+l+c)/3",
        "100-100/(1+pos14/neg14)",
        "0..100",
        S,
        15,
    )
    clv = (((c - lo) - (h - c)) / (h - lo)).where(h > lo, 0.0)
    mv = clv * v
    f.add(
        "cmf_20",
        mv.rolling(20, min_periods=20).sum() / v.rolling(20, min_periods=20).sum(),
        "money_flow",
        "Chaikin Money Flow(20)",
        "sum20(clv*v)/sum20(v)",
        "-1..1",
        S,
        20,
    )
    ad = mv.cumsum()
    f.add(
        "ad_chg_20",
        (ad - ad.shift(20)) / sma(v, 20),
        "money_flow",
        "20-session change of the A/D line / SMA20(volume) (= 20 x cmf_20)",
        "(AD_t-AD_(t-20))/sma20(v)",
        "sessions of volume",
        S,
        21,
    )


def build_extra_features(ohlcv: pd.DataFrame) -> tuple[pd.DataFrame, list[FeatureSpec]]:
    f = _Collector(ohlcv.index)
    _squeeze(f, ohlcv)
    _ohlc_vol(f, ohlcv)
    _trend_strength(f, ohlcv)
    _money_flow(f, ohlcv)
    return f.frame, f.specs
