"""Study S4 targets (decision record 31-1): R1 slope flip and R2 momentum reversal.

Hand cases, an independent loop implementation, and the label form of the no-look-ahead checks: a
label at t may read bars up to t+h and nothing later; the last h rows are unknown.
"""

import math

import numpy as np
import pandas as pd
import pytest
from test_labels import imported_modules

from soxl_alert.indicators.moving_average import sma
from soxl_alert.indicators.slope import slope_basis, slope_sign
from soxl_alert.labels import regime as R
from soxl_alert.labels.events import LabelScenario, make_labels


@pytest.fixture
def long_ohlcv():
    rng = np.random.default_rng(31)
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


def signs(values):
    idx = pd.bdate_range("2020-01-02", periods=len(values), name="date")
    return pd.Series(values, index=idx, dtype=float)


# ----------------------------------------------------------------------------- slope basis
def test_slope_basis_is_twenty_times_the_sma20_five_session_change(long_ohlcv):
    c = long_ohlcv["close"]
    b = slope_basis(c)
    ma = sma(c, 20)
    assert b.iloc[:24].isna().all() and b.iloc[24:].notna().all()
    np.testing.assert_allclose(b.iloc[24:] / 20, (ma - ma.shift(5)).iloc[24:], rtol=0, atol=1e-9)
    slope = ma / ma.shift(5) - 1  # the catalog feature e_center_slope_5
    clear = slope.abs() > 1e-9
    assert (np.sign(slope[clear]) == slope_sign(c)[clear]).all()


def test_slope_sign_is_exactly_zero_on_flat_prices():
    c = signs([25.0] * 60)
    s = slope_sign(c)
    assert s.iloc[:24].isna().all() and (s.iloc[24:] == 0).all()
    lab = R.slope_flip_labels(c)
    assert lab["y"].isna().all()  # s(t) = 0 is not a sample


# ----------------------------------------------------------------------------- R1 from signs
def test_r1_event_needs_three_opposite_sessions_inside_the_ten_session_window():
    #          t  +1 +2 +3 +4 +5 +6 +7 +8 +9 +10 +11 +12
    base = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    inside = base.copy()
    inside[8:11] = [-1, -1, -1]  # sessions t+8, t+9, t+10
    late = base.copy()
    late[9:12] = [-1, -1, -1]  # t+9, t+10, t+11: the third session is outside the window
    two = base.copy()
    two[3:5] = [-1, -1]  # only two sessions
    broken = base.copy()
    broken[3:6] = [-1, 0, -1]  # a zero sign breaks the run
    out = {
        k: R.slope_flip_from_signs(signs(v))
        for k, v in {"inside": inside, "late": late, "two": two, "broken": broken}.items()
    }
    assert out["inside"]["y"].iloc[0] == 1 and out["inside"]["first"].iloc[0] == 8
    assert out["late"]["y"].iloc[0] == 0 and math.isnan(out["late"]["first"].iloc[0])
    assert out["two"]["y"].iloc[0] == 0
    assert out["broken"]["y"].iloc[0] == 0


def test_r1_counts_both_directions_and_skips_zero_states():
    down_to_up = [-1, -1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    lab = R.slope_flip_from_signs(signs(down_to_up))
    assert lab["y"].iloc[0] == 1 and lab["state"].iloc[0] == -1 and lab["first"].iloc[0] == 2
    zero_state = [0, -1, -1, -1, 1, 1, 1, 1, 1, 1, 1, 1]
    lab0 = R.slope_flip_from_signs(signs(zero_state))
    assert math.isnan(lab0["y"].iloc[0]) and lab0["y"].iloc[1] == 1


def test_r1_last_ten_rows_and_undefined_states_are_unknown():
    s = signs([np.nan, np.nan] + [1] * 30)
    lab = R.slope_flip_from_signs(s)
    assert lab["y"].iloc[:2].isna().all()
    assert lab["y"].iloc[2:-10].notna().all() and lab["y"].iloc[-10:].isna().all()
    assert (lab["t1"].iloc[:-10].to_numpy() == s.index[10:].to_numpy()).all()
    assert lab["t1"].iloc[-10:].isna().all()


def _r1_loop(close: np.ndarray) -> np.ndarray:
    """Independent reference: plain loops over the definition in decision record 31-1."""
    n = len(close)
    b = np.full(n, np.nan)
    for t in range(24, n):
        b[t] = sum(close[t - i] for i in range(5)) - sum(close[t - 20 - i] for i in range(5))
    s = np.sign(b)
    y = np.full(n, np.nan)
    for t in range(24, n - 10):
        if s[t] == 0:
            continue
        y[t] = float(any(all(s[u + k] == -s[t] for k in range(3)) for u in range(t + 1, t + 9)))
    return y


def test_r1_matches_the_loop_reference(long_ohlcv):
    c = long_ohlcv["close"]
    lab = R.slope_flip_labels(c)
    np.testing.assert_array_equal(lab["y"].to_numpy(), _r1_loop(c.to_numpy()))
    y = lab["y"].dropna()
    assert 0.05 < y.mean() < 0.95  # both outcomes occur on a random walk
    assert set(lab["state"].dropna().unique()) == {-1.0, 1.0}


# ----------------------------------------------------------------------------- R2
def _r2_loop(close: np.ndarray) -> np.ndarray:
    n = len(close)
    y = np.full(n, np.nan)
    lr = np.diff(np.log(close))  # lr[i] = log(c[i+1]/c[i])
    for t in range(20, n - 20):
        p = close[t] / close[t - 20] - 1
        f = close[t + 20] / close[t] - 1
        sigma = np.std(lr[t - 20 : t], ddof=1)  # the 20 daily log returns ending at t
        thr = 0.5 * sigma * math.sqrt(20)
        y[t] = float(np.sign(p) * np.sign(f) == -1 and abs(f) >= thr)
    return y


def test_r2_matches_the_loop_reference(long_ohlcv):
    lab = R.momentum_reversal_labels(long_ohlcv)
    np.testing.assert_array_equal(lab["y"].to_numpy(), _r2_loop(long_ohlcv["close"].to_numpy()))
    assert lab["y"].iloc[:20].isna().all() and lab["y"].iloc[-20:].isna().all()
    assert (lab["t1"].iloc[:-20].to_numpy() == long_ohlcv.index[20:].to_numpy()).all()
    assert 0.02 < lab["y"].dropna().mean() < 0.6


def test_r2_is_the_label_module_close_vol_label_picked_by_the_past_sign(long_ohlcv):
    lab = R.momentum_reversal_labels(long_ohlcv)
    sc = LabelScenario("s4_r2", "close", "vol", vol_k=0.5, vol_window=20)
    base = make_labels(long_ohlcv, sc, 20)
    p = long_ohlcv["close"] / long_ohlcv["close"].shift(20) - 1
    expect = pd.Series(np.where(p > 0, base["down"], base["up"]), index=p.index).where(p.notna())
    pd.testing.assert_series_equal(lab["y"], expect, check_names=False)
    pd.testing.assert_series_equal(lab["threshold"], base["threshold"], check_names=False)
    assert (lab["state"].dropna() == np.sign(p.dropna())).all()


def test_r2_threshold_uses_the_daily_volatility_not_the_annualized_one(long_ohlcv):
    lab = R.momentum_reversal_labels(long_ohlcv)
    c = long_ohlcv["close"]
    i = 300
    sigma = np.log(c).diff().iloc[i - 19 : i + 1].std(ddof=1)
    assert lab["threshold"].iloc[i] == pytest.approx(0.5 * sigma * math.sqrt(20))
    assert lab["threshold"].iloc[i] < 0.5  # an annualized sigma would give several hundred percent


def test_r2_zero_past_return_is_not_an_event():
    n = 80
    idx = pd.bdate_range("2020-01-02", periods=n, name="date")
    close = np.linspace(20.0, 30.0, n)
    close[40] = close[20]  # p(40) = 0 exactly
    close[60] = close[40] * 0.5  # a large move afterwards
    d = pd.DataFrame({"open": close, "high": close, "low": close, "close": close}, index=idx)
    lab = R.momentum_reversal_labels(d)
    assert lab["state"].iloc[40] == 0 and lab["y"].iloc[40] == 0


# ----------------------------------------------------------------------------- no look-ahead
@pytest.mark.parametrize("target,h", [("r1", 10), ("r2", 20)])
def test_labels_read_nothing_after_the_label_end(long_ohlcv, target, h):
    full = R.regime_labels(long_ohlcv)
    cols = [c for c in full.columns if c.startswith(f"{target}__")]
    for cut in (120, 400, 650):
        part = R.regime_labels(long_ohlcv.iloc[:cut])
        known = cut - h  # rows whose label end lies inside the cut
        pd.testing.assert_frame_equal(full[cols].iloc[:known], part[cols].iloc[:known])
        assert part[f"{target}__y"].iloc[known:].isna().all()
        assert part[f"{target}__t1"].iloc[known:].isna().all()
    shocked = long_ohlcv.copy()
    q = 400
    shocked.iloc[q:] = shocked.iloc[q:] * np.linspace(0.3, 3.0, len(shocked) - q)[:, None]
    moved = R.regime_labels(shocked)
    pd.testing.assert_frame_equal(full[cols].iloc[: q - h], moved[cols].iloc[: q - h])
    assert (
        not full[f"{target}__y"]
        .iloc[q - h : q + 60]
        .equals(moved[f"{target}__y"].iloc[q - h : q + 60])
    )  # the shock does reach the labels that look at it


def test_wide_frame_columns_and_nan_input_is_refused(long_ohlcv):
    lab = R.regime_labels(long_ohlcv)
    assert list(lab.columns) == [
        "r1__y",
        "r1__state",
        "r1__first",
        "r1__t1",
        "r2__y",
        "r2__state",
        "r2__threshold",
        "r2__t1",
    ]
    bad = long_ohlcv.copy()
    bad.iloc[50, bad.columns.get_loc("close")] = np.nan
    with pytest.raises(ValueError):
        R.regime_labels(bad)


def test_regime_label_module_does_not_import_features():
    assert not any(m.startswith("soxl_alert.features") for m in imported_modules(R))
