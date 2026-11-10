"""Study S4 features and comparators (decision record 31-2, 31-3): the ``ma_slope`` group, the
mechanical flat-price projection (``mech``) and the simple-rule scores. No look-ahead, metadata
format, hand checks, and the projection against a literal rebuild of the projected path."""

import math

import numpy as np
import pandas as pd
import pytest
from test_labels import imported_modules

from soxl_alert.features import regime as FR
from soxl_alert.features.build import FeatureSpec, build_features
from soxl_alert.features.extra import build_extra_features
from soxl_alert.indicators.slope import slope_basis, slope_sign
from soxl_alert.labels import regime as LR
from soxl_alert.labels.events import LabelScenario, threshold_series


@pytest.fixture
def long_ohlcv():
    rng = np.random.default_rng(11)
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


def _rules(d: pd.DataFrame) -> pd.DataFrame:
    base, _, _ = build_features(d)
    return FR.simple_rule_scores(d["close"], base["bear_div_20"], base["bull_div_20"])


BUILDERS = {
    "features": lambda d: FR.build_regime_features(d)[0],
    "projection": lambda d: FR.projected_basis(d["close"]),
    "rules": _rules,
}


# ----------------------------------------------------------------------------- no look-ahead
@pytest.mark.parametrize("name", sorted(BUILDERS))
def test_prefix_invariance(name, long_ohlcv):
    fn = BUILDERS[name]
    full = fn(long_ohlcv)
    for cut in (60, 300, 550):
        part = fn(long_ohlcv.iloc[:cut])
        pd.testing.assert_frame_equal(full.iloc[:cut], part, rtol=0, atol=1e-12)


@pytest.mark.parametrize("name", sorted(BUILDERS))
def test_future_rewrite_does_not_move_past(name, long_ohlcv):
    fn = BUILDERS[name]
    base = fn(long_ohlcv)
    shocked = long_ohlcv.copy()
    shocked.iloc[400:] = shocked.iloc[400:] * np.linspace(0.3, 3.0, len(shocked) - 400)[:, None]
    moved = fn(shocked)
    pd.testing.assert_frame_equal(base.iloc[:400], moved.iloc[:400], atol=1e-12)
    assert not base.iloc[400:].equals(moved.iloc[400:])


# ----------------------------------------------------------------------------- metadata
def test_metadata_format_groups_and_no_name_clash(long_ohlcv):
    frame, specs = FR.build_regime_features(long_ohlcv)
    assert all(isinstance(s, FeatureSpec) for s in specs)
    assert {s.group for s in specs} == set(FR.GROUPS) == {"ma_slope", "mech"}
    assert [s.name for s in specs] == list(frame.columns)
    assert sum(s.group == "ma_slope" for s in specs) == 22
    assert sorted(s.name for s in specs if s.group == "mech") == sorted(FR.MECH_FEATURES)
    for s in specs:
        assert s.description and s.formula and s.unit and s.sources == ("soxl",) and s.lookback > 0
        first = frame[s.name].first_valid_index()
        assert first is not None
        pos = frame.index.get_loc(first)
        assert s.lookback - 1 <= pos <= s.lookback + 30, s.name  # defined once the window is full
    base, base_specs, _ = build_features(long_ohlcv)
    extra, extra_specs = build_extra_features(long_ohlcv)
    assert not set(frame.columns) & (set(base.columns) | set(extra.columns))
    assert not {s.group for s in specs} & {s.group for s in [*base_specs, *extra_specs]}


# ----------------------------------------------------------------------------- ma_slope
def test_ma_slope_values_and_the_six_duplicates_of_existing_features(long_ohlcv):
    f, _ = FR.build_regime_features(long_ohlcv)
    base, _, _ = build_features(long_ohlcv)
    same = {
        "sma20_slope_5": "e_center_slope_5",
        "ma_gap_5_20": "ma5_vs_ma20",
        "px_vs_sma5": "close_vs_ma5",
        "px_vs_sma20": "dist_e_center",
        "px_vs_sma200": "close_vs_ma200",
        "rsi_slope_5": "rsi_chg_5",
    }
    for new, old in same.items():
        np.testing.assert_allclose(f[new], base[old], rtol=0, atol=1e-12, equal_nan=True)
    c = long_ohlcv["close"]
    i = 400
    m60 = lambda j: c.iloc[j - 59 : j + 1].mean()  # noqa: E731
    slope = lambda j: m60(j) / m60(j - 5) - 1  # noqa: E731
    assert f["sma60_slope_5"].iloc[i] == pytest.approx(slope(i))
    assert f["sma60_slope_chg_5"].iloc[i] == pytest.approx(slope(i) - slope(i - 5))
    m20 = lambda j: c.iloc[j - 19 : j + 1].mean()  # noqa: E731
    gap = lambda j: m20(j) / m60(j) - 1  # noqa: E731
    assert f["ma_gap_20_60"].iloc[i] == pytest.approx(gap(i))
    assert f["ma_gap_20_60_chg_5"].iloc[i] == pytest.approx(gap(i) - gap(i - 5))
    assert f["px_vs_sma60"].iloc[i] == pytest.approx(c.iloc[i] / m60(i) - 1)
    assert f["sto_d_slope_5"].iloc[i] == pytest.approx(
        base["sto_d"].iloc[i] - base["sto_d"].iloc[i - 5]
    )
    assert f["sto_k_slope_5"].iloc[i] == pytest.approx(
        base["sto_k"].iloc[i] - base["sto_k"].iloc[i - 5]
    )


# ----------------------------------------------------------------------------- mechanical
def _flat_path(close: pd.Series, t: int, steps: int = 10) -> pd.Series:
    """The closes up to t followed by ``steps`` sessions at the close of t."""
    vals = list(close.iloc[: t + 1]) + [close.iloc[t]] * steps
    return pd.Series(vals, index=pd.RangeIndex(len(vals)), dtype=float)


def test_projection_is_the_slope_basis_of_the_literally_flat_path(long_ohlcv):
    c = long_ohlcv["close"]
    proj = FR.projected_basis(c)
    assert list(proj.columns) == list(range(1, 11))
    for t in (24, 25, 60, 333, 699):
        b = slope_basis(_flat_path(c, t))
        for j in range(1, 11):
            assert proj.iloc[t][j] == b.iloc[t + j], (t, j)  # same additions in the same order
    for j in range(1, 11):  # column j subtracts closes back to t-(24-j)
        assert proj.index.get_loc(proj[j].first_valid_index()) == 24 - j


def test_mechanical_forecast_is_the_r1_rule_on_the_projected_path(long_ohlcv):
    c = long_ohlcv["close"]
    f, _ = FR.build_regime_features(long_ohlcv)
    for t in range(24, 700, 7):
        path = _flat_path(c, t)
        lab = LR.slope_flip_from_signs(slope_sign(path)).iloc[t]
        assert f["mech_flip"].iloc[t] == lab["y"], t
        first = 11.0 if math.isnan(lab["first"]) else lab["first"]
        assert f["mech_first_flip"].iloc[t] == first, t
    known = f["mech_flip"].notna()
    assert ((f["mech_margin_raw"] > 0) == (f["mech_flip"] == 1))[known].all()
    assert ((f["mech_margin"] > 0) == (f["mech_flip"] == 1))[known].all()
    assert 0.02 < f["mech_flip"].mean() < 0.9


def test_when_prices_do_stay_flat_the_forecast_equals_the_label(long_ohlcv):
    c = long_ohlcv["close"]
    seen = set()
    for t in range(100, 680, 20):
        flat = c.copy()
        flat.iloc[t + 1 : t + 11] = flat.iloc[t]
        y = LR.slope_flip_labels(flat)["y"].iloc[t]
        d = long_ohlcv.assign(close=flat)
        assert FR.build_regime_features(d)[0]["mech_flip"].iloc[t] == y
        seen.add(y)
    assert seen == {0.0, 1.0}  # both outcomes were exercised


def test_mechanical_scores_by_hand(long_ohlcv):
    c = long_ohlcv["close"]
    f, _ = FR.build_regime_features(long_ohlcv)
    t = 333
    s = slope_sign(c).iloc[t]
    b = slope_basis(_flat_path(c, t))
    against = [-s * b.iloc[t + j] for j in range(1, 11)]  # index j-1
    m = max(min(against[u - 1 : u + 2]) for u in range(1, 9)) / (20 * c.iloc[t])
    sigma = np.log(c).diff().iloc[t - 19 : t + 1].std(ddof=1)
    assert f["mech_margin_raw"].iloc[t] == pytest.approx(m)
    assert f["mech_margin"].iloc[t] == pytest.approx(m / sigma)
    assert f["mech_slope_now"].iloc[t] == pytest.approx(abs(b.iloc[t]) / (20 * c.iloc[t] * sigma))
    assert f["mech_path_min"].iloc[t] == pytest.approx(-max(against) / (20 * c.iloc[t] * sigma))
    # the same sigma as the label module's volatility threshold (k * sigma * sqrt(h))
    sc = LabelScenario("x", "close", "vol", vol_k=1.0, vol_window=20)
    assert threshold_series(c, sc, 1).iloc[t] == pytest.approx(sigma)


def test_mechanical_features_are_undefined_without_a_slope_sign():
    idx = pd.bdate_range("2020-01-02", periods=80, name="date")
    flat = pd.Series(25.0, index=idx)
    d = pd.DataFrame({"open": flat, "high": flat, "low": flat, "close": flat, "volume": 1e6})
    f, _ = FR.build_regime_features(d)
    assert f[list(FR.MECH_FEATURES)].isna().all().all()


# ----------------------------------------------------------------------------- simple rules
def test_rule_cross_is_the_distance_beyond_sma20_against_the_state(long_ohlcv):
    c = long_ohlcv["close"]
    base, _, _ = build_features(long_ohlcv)
    r1 = FR.simple_rule_scores(c, base["bear_div_20"], base["bull_div_20"])
    s = slope_sign(c)
    np.testing.assert_allclose(
        r1["rule_cross"], -s * base["dist_e_center"], rtol=0, atol=1e-12, equal_nan=True
    )
    up_below = (s == 1) & (base["dist_e_center"] < 0)
    assert up_below.any() and (r1["rule_cross"][up_below] > 0).all()
    state = np.sign(c / c.shift(20) - 1)
    r2 = FR.simple_rule_scores(c, base["bear_div_20"], base["bull_div_20"], state=state)
    np.testing.assert_allclose(
        r2["rule_cross"], -state * base["dist_e_center"], rtol=0, atol=1e-12, equal_nan=True
    )
    assert not r1["rule_cross"].equals(r2["rule_cross"])


def test_rule_div_is_the_recency_of_the_opposing_divergence_flag():
    n = 200
    idx = pd.bdate_range("2020-01-02", periods=n, name="date")
    close = pd.Series(np.linspace(20, 40, n), index=idx)
    bear = pd.Series(0.0, index=idx)
    bull = pd.Series(0.0, index=idx)
    bear.iloc[:10] = np.nan  # flags undefined at the start
    bull.iloc[:10] = np.nan
    bear.iloc[100] = 1.0
    bull.iloc[120] = 1.0
    state = pd.Series(1.0, index=idx)
    state.iloc[150:] = -1.0
    state.iloc[160] = 0.0
    r = FR.simple_rule_scores(close, bear, bull, state=state)["rule_div"]
    assert r.iloc[:70].isna().all()  # needs 61 defined flags (rows 10..70)
    assert r.iloc[70] == -61  # none within 60 sessions
    assert r.iloc[100] == 0 and r.iloc[103] == -3  # state +1 reads the bearish flag
    assert r.iloc[120] == -20  # ... and ignores the bullish one
    assert r.iloc[149] == -49
    assert r.iloc[150] == -30 and r.iloc[180] == -60  # state -1 reads the bullish flag
    assert r.iloc[181] == -61
    assert math.isnan(r.iloc[160])  # no state, no score


def test_regime_feature_module_does_not_import_labels():
    assert not any(m.startswith("soxl_alert.labels") for m in imported_modules(FR))
