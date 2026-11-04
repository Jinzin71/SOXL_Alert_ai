import numpy as np
import pandas as pd
import pytest

from soxl_alert.features.build import (
    availability_violations,
    build_features,
    cross,
    pct_rank,
    streak,
)


def series_frame(idx, seed, base=50.0, vol=0.03):
    rng = np.random.default_rng(seed)
    n = len(idx)
    c = base * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = c * np.exp(rng.normal(0, 0.005, n))
    h = np.maximum(o, c) * (1 + rng.uniform(0, 0.02, n))
    lo = np.minimum(o, c) * (1 - rng.uniform(0, 0.02, n))
    v = rng.integers(1_000_000, 9_000_000, n).astype(float)
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "volume": v}, index=idx)


@pytest.fixture(scope="module")
def sources():
    aux_idx = pd.bdate_range("2019-01-02", periods=760, name="date")
    soxl_idx = aux_idx[260:]  # aux history starts before SOXL, like the real store
    aux = {k: series_frame(aux_idx, s) for k, s in (("soxx", 1), ("qqq", 2), ("spy", 3))}
    vix = series_frame(aux_idx, 4, base=20)[["close"]]
    aux["vix"] = vix
    return series_frame(soxl_idx, 9), aux


def test_every_feature_has_complete_metadata(sources):
    soxl, aux = sources
    feats, specs, disabled = build_features(soxl, aux)
    assert list(feats.columns) == [s.name for s in specs]
    for s in specs:
        assert s.description and s.formula and s.unit and s.sources and s.lookback >= 1
    assert {d.group for d in disabled} == {"semiconductor_breadth"}


def test_missing_aux_group_is_disabled_not_filled(sources):
    soxl, aux = sources
    feats, _, disabled = build_features(soxl, {k: v for k, v in aux.items() if k != "vix"})
    assert "vix" not in feats and "market:vix" in {d.group for d in disabled}


def test_aux_session_gap_stays_nan(sources):
    soxl, aux = sources
    gap_day = soxl.index[300]
    holed = dict(aux)
    holed["soxx"] = aux["soxx"].drop(gap_day)
    feats, _, _ = build_features(soxl, holed)
    assert np.isnan(feats.loc[gap_day, "soxx_ret_1"])  # not forward-filled


def test_aux_history_before_soxl_is_used(sources):
    soxl, aux = sources
    from soxl_alert.data import calendar

    feats, _, _ = build_features(soxl, aux)
    first_session = next(d for d in soxl.index if calendar.is_session(d.date()))
    assert first_session == soxl.index[1]  # the synthetic index starts on New Year's Day
    assert np.isnan(feats["soxx_vs_ma200"].iloc[0])  # holiday row: no aux bar, stays NaN
    assert feats.loc[first_session, "soxx_vs_ma200"] == feats.loc[first_session, "soxx_vs_ma200"]


@pytest.mark.parametrize("cut", [150, 300, 450])
def test_features_prefix_invariant(sources, cut):
    soxl, aux = sources
    full, _, _ = build_features(soxl, aux)
    last = soxl.index[cut - 1]
    part, _, _ = build_features(soxl.iloc[:cut], {k: v.loc[:last] for k, v in aux.items()})
    pd.testing.assert_frame_equal(full.iloc[:cut], part, rtol=0, atol=1e-12)


def test_future_rewrite_of_any_source_does_not_move_past(sources):
    soxl, aux = sources
    base, _, _ = build_features(soxl, aux)
    t = soxl.index[350]
    s2 = soxl.copy()
    s2.loc[s2.index > t] *= 2.5
    a2 = {k: v.copy() for k, v in aux.items()}
    for v in a2.values():
        v.loc[v.index > t] *= 0.4
    moved, _, _ = build_features(s2, a2)
    pd.testing.assert_frame_equal(base.loc[:t], moved.loc[:t], rtol=0, atol=1e-12)


def test_availability_check_flags_late_source(sources):
    soxl, aux = sources
    feats, specs, _ = build_features(soxl, aux)
    idx = feats.index
    on_time = pd.Series(
        pd.DatetimeIndex(idx).tz_localize("America/New_York") + pd.Timedelta(hours=16, minutes=15),
        index=idx,
    ).dt.tz_convert("UTC")
    avail = {k: on_time for k in ("soxl", "soxx", "qqq", "spy", "vix")}
    assert availability_violations(idx, avail, specs).empty
    late = on_time.copy()
    late.iloc[123] = late.iloc[123] + pd.Timedelta(days=1)
    v = availability_violations(idx, {**avail, "vix": late}, specs)
    assert list(v["source"]) == ["vix"] and v["date"].iloc[0] == idx[123]
    missing = availability_violations(idx, {k: on_time for k in ("soxl", "soxx")}, specs)
    assert set(missing.loc[missing["issue"] == "no available_at metadata", "source"]) == {
        "qqq",
        "spy",
        "vix",
    }


def test_helpers():
    s = pd.Series([True, True, False, True])
    assert list(streak(s)) == [1, 2, 0, 1]
    a, b = pd.Series([1.0, 3, 1]), pd.Series([2.0, 2, 2])
    assert list(cross(a, b).iloc[1:]) == [1, -1]
    assert pct_rank(pd.Series([1.0, 2, 3, 0]), 3).iloc[-1] == pytest.approx(1 / 3)


def test_feature_module_does_not_import_labels():
    from test_labels import imported_modules

    import soxl_alert.features.build as fb

    assert not any(m.startswith("soxl_alert.labels") for m in imported_modules(fb))
