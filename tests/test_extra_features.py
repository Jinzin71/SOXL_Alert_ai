"""Study S3 indicator groups (decision record 25): no look-ahead, metadata format, hand checks."""

import math

import numpy as np
import pandas as pd
import pytest

from soxl_alert.features.build import FeatureSpec, build_features
from soxl_alert.features.extra import GROUPS, build_extra_features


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


def test_prefix_invariance(long_ohlcv):
    full, _ = build_extra_features(long_ohlcv)
    for cut in (60, 300, 550):
        part, _ = build_extra_features(long_ohlcv.iloc[:cut])
        pd.testing.assert_frame_equal(full.iloc[:cut], part, rtol=0, atol=1e-12)


def test_future_rewrite_does_not_move_past(long_ohlcv):
    base, _ = build_extra_features(long_ohlcv)
    shocked = long_ohlcv.copy()
    shocked.iloc[400:] = shocked.iloc[400:] * np.linspace(0.3, 3.0, len(shocked) - 400)[:, None]
    moved, _ = build_extra_features(shocked)
    pd.testing.assert_frame_equal(base.iloc[:400], moved.iloc[:400], atol=1e-12)


def test_metadata_format_groups_and_no_name_clash(long_ohlcv):
    frame, specs = build_extra_features(long_ohlcv)
    assert all(isinstance(s, FeatureSpec) for s in specs)
    assert {s.group for s in specs} == set(GROUPS)
    assert [s.name for s in specs] == list(frame.columns)
    for s in specs:
        assert s.description and s.formula and s.unit and s.sources == ("soxl",) and s.lookback > 0
        first = frame[s.name].first_valid_index()
        assert first is not None
        assert frame.index.get_loc(first) <= s.lookback + 30, s.name  # defined soon after lookback
    base, base_specs, _ = build_features(long_ohlcv)
    assert not set(frame.columns) & set(base.columns)
    assert not {s.group for s in specs} & {s.group for s in base_specs}


def test_hand_checks(long_ohlcv):
    f, _ = build_extra_features(long_ohlcv)
    d = long_ohlcv
    i = 300
    w = d["close"].iloc[i - 19 : i + 1]
    width = 4 * w.std(ddof=0) / w.mean()
    assert f["bb_width_20"].iloc[i] == pytest.approx(width)
    hl = np.log(d["high"] / d["low"]).iloc[i - 19 : i + 1]
    assert f["park_20"].iloc[i] == pytest.approx(
        math.sqrt((hl**2).mean() / (4 * math.log(2))) * math.sqrt(252)
    )
    assert f["ad_chg_20"].iloc[i] == pytest.approx(20 * f["cmf_20"].iloc[i])
    assert set(f["squeeze_on"].dropna().unique()) <= {0.0, 1.0}
    assert set(f["nr7"].dropna().unique()) <= {0.0, 1.0}
    assert (f["adx_14"].dropna().between(0, 100)).all()
    assert (f["mfi_14"].dropna().between(0, 100)).all()
    on = f["squeeze_on"].fillna(0).to_numpy()
    days = f["squeeze_days"].fillna(0).to_numpy()
    for j in range(1, len(on)):
        assert days[j] == (days[j - 1] + 1 if on[j] else 0)
