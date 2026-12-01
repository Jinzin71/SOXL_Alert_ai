"""Swing indicators and conditions (decision record 37): no look-ahead, the metadata format, known
values of Bollinger(20, 2.0) / SMA60, and the C1-C3 boundaries (cross day, 3-session window,
floors 30 and 20)."""

import numpy as np
import pandas as pd
import pytest

from soxl_alert.features.build import FeatureSpec, build_features
from soxl_alert.features.swing import CONDITIONS, build_swing_features, forward_returns
from soxl_alert.indicators.suite import chart_indicators


@pytest.fixture
def ohlcv():
    rng = np.random.default_rng(37)
    n = 700
    idx = pd.bdate_range("2018-01-02", periods=n, name="date")
    close = 30 * np.exp(np.cumsum(rng.normal(0, 0.04, n)))
    open_ = close * np.exp(rng.normal(0, 0.01, n))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.03, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.03, n))
    vol = rng.integers(1_000_000, 50_000_000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx
    )


def test_prefix_invariance(ohlcv):
    full, _ = build_swing_features(ohlcv)
    for cut in (60, 300, 550):
        part, _ = build_swing_features(ohlcv.iloc[:cut])
        pd.testing.assert_frame_equal(full.iloc[:cut], part, rtol=0, atol=1e-12)


def test_future_rewrite_does_not_move_past(ohlcv):
    base, _ = build_swing_features(ohlcv)
    shocked = ohlcv.copy()
    shocked.iloc[400:] = shocked.iloc[400:] * np.linspace(0.3, 3.0, len(shocked) - 400)[:, None]
    moved, _ = build_swing_features(shocked)
    pd.testing.assert_frame_equal(base.iloc[:400], moved.iloc[:400], atol=1e-12)


def test_metadata_format_and_no_name_clash(ohlcv):
    frame, specs = build_swing_features(ohlcv)
    assert all(isinstance(s, FeatureSpec) and s.group == "swing" for s in specs)
    assert [s.name for s in specs] == list(frame.columns)
    assert all(s.description and s.formula and s.unit and s.lookback >= 1 for s in specs)
    base, base_specs = build_features(ohlcv, {}, None)[:2]
    assert not set(frame.columns) & set(base.columns)  # beside the T7 features, not replacing
    # the lookback is never understated: every value is defined from it on
    for s in specs:
        assert frame[s.name].iloc[s.lookback - 1 :].notna().all(), s.name


def test_known_values_of_bollinger_and_sma60(ohlcv):
    frame, _ = build_swing_features(ohlcv)
    c = ohlcv["close"].to_numpy()
    t = 500
    w = c[t - 19 : t + 1]
    mid, sd = w.mean(), w.std(ddof=0)  # population std (Bollinger's own definition)
    assert frame["bb_mid"].iloc[t] == pytest.approx(mid)
    assert frame["bb_upper"].iloc[t] == pytest.approx(mid + 2 * sd)
    assert frame["bb_lower"].iloc[t] == pytest.approx(mid - 2 * sd)
    assert frame["bb_pct_b"].iloc[t] == pytest.approx((c[t] - (mid - 2 * sd)) / (4 * sd))
    assert frame["bb_band_width"].iloc[t] == pytest.approx(4 * sd / mid)
    widths = frame["bb_band_width"].to_numpy()[t - 251 : t + 1]
    assert frame["bb_band_width_rank_252"].iloc[t] == pytest.approx((widths <= widths[-1]).mean())
    m60 = c[t - 59 : t + 1].mean()
    m60_5 = c[t - 64 : t - 4].mean()
    assert frame["sma60"].iloc[t] == pytest.approx(m60)
    assert frame["sma60_slope_sign"].iloc[t] == np.sign(m60 - m60_5)
    assert frame["sma60_distance"].iloc[t] == pytest.approx(c[t] / m60 - 1)
    # the MTS RSI / stochastic are reused, not redefined
    ind = chart_indicators(ohlcv)
    assert frame.index.equals(ind.index)


def test_c1_against_an_independent_loop(ohlcv):
    frame, _ = build_swing_features(ohlcv)
    c = ohlcv["close"].to_numpy()
    lo = frame["bb_lower"].to_numpy()
    for t in range(25, len(c)):
        ret = [c[u - 1] < lo[u - 1] and c[u] >= lo[u] for u in (t, t - 1, t - 2)]
        assert frame["swing_c1"].iloc[t] == float(any(ret) and c[t] >= lo[t]), t
    assert frame["swing_c1"].sum() > 0  # the walk has some returns


def frame_with(rsi, sig, k, d):
    """The conditions on a hand-made indicator frame (prices flat, so C1 is 0)."""
    n = len(rsi)
    idx = pd.bdate_range("2020-01-02", periods=n, name="date")
    px = pd.Series(10.0, index=idx)
    ohlcv = pd.DataFrame({"open": px, "high": px, "low": px, "close": px, "volume": px})
    ind = pd.DataFrame({"rsi": rsi, "rsi_signal": sig, "sto_k": k, "sto_d": d}, index=idx)
    frame, _ = build_swing_features(ohlcv, ind=ind)
    return frame


def test_c2_cross_day_window_and_floor():
    n = 30
    rsi = np.full(n, 40.0)
    sig = np.full(n, 45.0)
    rsi[9], sig[9] = 30.0, 31.0  # the day before the cross: RSI 30 <= floor, RSI <= Signal
    rsi[10], sig[10] = 33.0, 31.5  # cross on 10
    rsi[11:], sig[11:] = 34.0, 32.0  # stays above (no new cross)
    k = np.full(n, 50.0)
    d = np.full(n, 50.0)
    f = frame_with(rsi, sig, k, d)
    assert f["swing_c2"].iloc[9] == 0 and f["swing_c2"].iloc[10] == 1  # the cross day counts
    assert f["swing_c2"].iloc[12] == 1 and f["swing_c2"].iloc[13] == 0  # t-2 in, t-3 out
    rsi2 = rsi.copy()
    rsi2[9] = 30.01  # just above the floor the day before: no condition
    assert frame_with(rsi2, sig, k, d)["swing_c2"].iloc[10] == 0
    assert set(f["swing_c3"].dropna().unique()) == {0.0}


def test_c3_cross_day_window_and_floor():
    n = 40
    rsi = np.full(n, 50.0)
    sig = np.full(n, 50.0)
    k = np.full(n, 30.0)
    d = np.full(n, 35.0)
    k[24], d[24] = 20.0, 22.0
    k[25], d[25] = 24.0, 21.0  # cross on 25 from %K 20 <= 20
    k[26:], d[26:] = 26.0, 23.0
    f = frame_with(rsi, sig, k, d)
    assert f["swing_c3"].iloc[25] == 1 and f["swing_c3"].iloc[27] == 1
    assert f["swing_c3"].iloc[28] == 0 and f["swing_c3"].iloc[24] == 0
    k2 = k.copy()
    k2[24] = 20.5
    assert frame_with(rsi, sig, k2, d)["swing_c3"].iloc[25] == 0
    assert f["swing_c1"].iloc[25] == 0  # flat prices never leave the band
    assert f["swing_count"].iloc[25] == 1


def test_count_and_forward_returns(ohlcv):
    frame, _ = build_swing_features(ohlcv)
    t = 400
    assert frame["swing_count"].iloc[t] == frame[list(CONDITIONS)].iloc[t].sum()
    fr = forward_returns(ohlcv["close"])
    c = ohlcv["close"]
    assert fr["ret_5"].iloc[t] == pytest.approx(c.iloc[t + 5] / c.iloc[t] - 1)
    assert fr["ret_20"].iloc[-20:].isna().all()
