import datetime as dt

import pandas as pd
import pytest
from conftest import MANIFEST, ROOT, raw_available

from soxl_alert.config import load_config
from soxl_alert.data.loader import OhlcvData, SourceMeta, load_source
from soxl_alert.data.validation import cross_check_close, validate_ohlcv


def make(df: pd.DataFrame, order="ascending") -> OhlcvData:
    return OhlcvData(df, SourceMeta("t", "mem", "0" * 64, file_order=order, rows=len(df)))


def clean(n=10) -> pd.DataFrame:
    idx = pd.DatetimeIndex(
        pd.bdate_range("2024-01-16", periods=n), name="date"
    )  # 01-16..01-29: no holidays
    c = pd.Series(range(10, 10 + n), index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 100.0})


def test_clean_series_has_no_errors_or_warnings():
    rep = validate_ohlcv(make(clean()))
    assert rep.ok
    assert rep.codes("WARNING") == set()


def test_duplicates_are_errors():
    df = clean()
    df = pd.concat([df, df.iloc[[3]]]).sort_index()
    rep = validate_ohlcv(make(df))
    assert "duplicate_dates" in rep.codes("ERROR")


def test_weekend_and_holiday_rows_are_errors():
    df = clean()
    extra = pd.DataFrame(
        df.iloc[[0]].to_numpy(),
        columns=df.columns,
        index=pd.DatetimeIndex([pd.Timestamp("2024-01-06")], name="date"),
    )
    rep = validate_ohlcv(make(pd.concat([df, extra]).sort_index()))
    assert "non_session_dates" in rep.codes("ERROR")


def test_missing_session_is_warning():
    rep = validate_ohlcv(make(clean().drop(pd.Timestamp("2024-01-19"))))
    issue = next(i for i in rep.issues if i.code == "missing_sessions")
    assert issue.severity == "WARNING" and issue.examples == ["2024-01-19"]


def test_mlk_day_not_reported_missing():
    idx = pd.DatetimeIndex(["2024-01-12", "2024-01-16"], name="date")  # MLK Day is 2024-01-15
    df = pd.DataFrame(
        {
            "open": [1.0, 1],
            "high": [1.0, 1],
            "low": [1.0, 1],
            "close": [1.0, 1],
            "volume": [1.0, 1],
        },
        index=idx,
    )
    assert "missing_sessions" not in validate_ohlcv(make(df)).codes()


def test_ohlc_violation_flagged_with_tolerance():
    df = clean()
    df.iloc[2, df.columns.get_loc("high")] = df["close"].iloc[2] * (1 - 1e-7)  # inside tolerance
    assert validate_ohlcv(make(df)).ok
    df.iloc[3, df.columns.get_loc("high")] = df["close"].iloc[3] * 0.99
    rep = validate_ohlcv(make(df))
    assert "ohlc_inconsistent" in rep.codes("ERROR")


def test_flat_bars_zero_volume_and_jump_are_warnings():
    df = clean()
    df.iloc[4, :4] = 12.0
    df.iloc[5, 4] = 0.0
    df.iloc[6:, :4] = df.iloc[6:, :4] * 3  # +200% overnight: unadjusted reverse split look
    rep = validate_ohlcv(make(df))
    assert {"flat_bars", "zero_volume", "suspect_jump"} <= rep.codes("WARNING")
    assert rep.ok


def test_bad_values_are_errors():
    df = clean()
    df.iloc[1, 3] = -1.0
    df.iloc[2, 4] = -5.0
    df.iloc[3, 0] = float("nan")
    codes = validate_ohlcv(make(df)).codes("ERROR")
    assert {"non_positive_price", "negative_volume", "missing_values"} <= codes


def test_unordered_file_is_warned():
    assert "file_unordered" in validate_ohlcv(make(clean(), order="unordered")).codes("WARNING")


def test_adjustment_detected():
    df = clean()
    df["adj_close"] = df["close"] * 0.9
    assert "adj_close_differs" in validate_ohlcv(make(df)).codes("INFO")
    df["adj_close"] = df["close"]
    assert "adj_close_equals_close" in validate_ohlcv(make(df)).codes("INFO")


def test_stale_data_flagged():
    rep = validate_ohlcv(make(clean()), as_of=dt.date(2024, 2, 6))
    assert "stale" in rep.codes("WARNING")
    assert (
        rep.stats["sessions_behind_as_of"] == 5
    )  # last row 01-29; expected 02-05: 01-30, 01-31, 02-01, 02-02, 02-05


def test_cross_check_ratio():
    a = make(clean())
    b_df = clean()
    b_df["close"] = b_df["close"] * 1.10
    cc = cross_check_close(a, make(b_df), tolerance=0.005)
    assert cc.overlap == 10 and cc.rows_over_tolerance == 10
    assert cc.median_ratio == pytest.approx(1.10)


needs_raw = pytest.mark.skipif(
    not raw_available("soxl_daily_user_2026-09-18.csv", "alphavantage_soxl_daily_2026-09-20.csv"),
    reason="raw data not present (see data/manifest.yaml)",
)


@needs_raw
@pytest.mark.needs_raw_data
def test_user_soxl_file_is_clean():
    d = load_source(MANIFEST, "soxl_user_daily", ROOT)
    rep = validate_ohlcv(d)
    assert rep.ok, [i for i in rep.issues if i.severity == "ERROR"]
    # While the final OOS was sealed only rows before 2024-01-02 were visible (3,476 rows to
    # 2023-12-29); since the one evaluation (2026-11-05) the whole file is read again.
    sealed = load_config()["research"]["oos_evaluated"] is False
    if sealed:
        assert rep.rows == 3476 and rep.last_date == "2023-12-29"
    else:
        assert rep.rows == 4157 and rep.last_date == "2026-09-18"
    assert rep.first_date == "2010-03-11"
    assert "missing_sessions" not in rep.codes()
    assert rep.stats["adj_close_equals_close_share"] == 1.0


@needs_raw
@pytest.mark.needs_raw_data
@pytest.mark.skipif(
    __import__("soxl_alert.research.periods", fromlist=["seal_cutoff"]).seal_cutoff(
        __import__("soxl_alert.config", fromlist=["load_config"]).load_config()
    )
    is not None,
    reason="the Alpha Vantage overlap (2026) lies in the sealed final OOS period",
)
def test_user_file_agrees_with_alpha_vantage_on_recent_sessions():
    a = load_source(MANIFEST, "soxl_user_daily", ROOT)
    b = load_source(MANIFEST, "soxl_alphavantage_daily", ROOT)
    cc = cross_check_close(a, b)
    assert cc.overlap == 100 and cc.only_in_other == 0
    assert cc.max_abs_rel_diff < 1e-6  # float32 rounding only; no dividend adjustment since 2025-09
