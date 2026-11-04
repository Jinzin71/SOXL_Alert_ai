import numpy as np
import pandas as pd
import pytest
from conftest import FIXTURES

from soxl_alert.indicators.rsi import rsi, rsi_signal

# StockCharts "RSI" ChartSchool worksheet (Wilder, 14): closes and published RSI values.
STOCKCHARTS_CLOSES = [
    44.3389,
    44.0902,
    44.1497,
    43.6124,
    44.3278,
    44.8264,
    45.0955,
    45.4245,
    45.8433,
    46.0826,
    45.8931,
    46.0328,
    45.6140,
    46.2820,
    46.2820,
    46.0028,
    46.0328,
    46.4116,
    46.2222,
    45.6439,
    46.2122,
    46.2521,
    45.7137,
    46.4515,
    45.7835,
    45.3548,
    44.0288,
    44.1783,
    44.2181,
    44.5672,
    43.4205,
    42.6628,
    43.1314,
]
STOCKCHARTS_RSI = [
    70.53,
    66.32,
    66.55,
    69.41,
    66.36,
    57.97,
    62.93,
    63.26,
    56.06,
    62.38,
    54.71,
    50.42,
    39.99,
    41.46,
    41.87,
    45.46,
    37.30,
    33.08,
    37.77,
]


def test_wilder_matches_stockcharts_worksheet():
    out = rsi(pd.Series(STOCKCHARTS_CLOSES), 14, "wilder")
    assert out.iloc[:14].isna().all()
    np.testing.assert_allclose(out.iloc[14:].round(2), STOCKCHARTS_RSI, atol=1e-9)


def test_hand_computed_period_2():
    c = pd.Series([1.0, 2, 3, 2, 3])
    np.testing.assert_allclose(rsi(c, 2, "cutler").iloc[2:], [100, 50, 50])
    np.testing.assert_allclose(rsi(c, 2, "wilder").iloc[2:], [100, 50, 75])


def test_edge_cases_follow_tradingview():
    assert rsi(pd.Series(np.arange(1.0, 20)), 14).dropna().eq(100).all()
    assert rsi(pd.Series(np.arange(20.0, 1, -1)), 14).dropna().eq(0).all()
    assert rsi(pd.Series(np.ones(20)), 14).dropna().eq(100).all()  # no movement: loss == 0


def test_nan_input_refused():
    with pytest.raises(ValueError):
        rsi(pd.Series([1.0, np.nan, 2.0]), 2)


def _sheet():
    q = pd.read_csv(FIXTURES / "qqq_weekly_2010_2026.csv", parse_dates=["Date"]).set_index("Date")[
        "Close"
    ]
    s = pd.read_csv(FIXTURES / "workbook_mode_sheet.csv")
    s.index = pd.to_datetime(s["week"].str.split("~").str[1])
    return q, s["rsi"]


def test_cutler_reproduces_users_google_sheet():
    """The DPsplit sheet's weekly QQQ RSI is Cutler's. Residuals come from single closes that
    differ by a cent between the sheet's GOOGLEFINANCE feed and this CSV (runs of ~14 weeks)."""
    q, sheet = _sheet()
    out = rsi(q, 14, "cutler")
    common = out.dropna().index.intersection(sheet.index)
    diff = (out[common] - sheet[common]).abs()
    assert len(common) == 827
    assert (diff < 1e-6).sum() >= 805
    assert diff.max() < 0.05


def test_wilder_converges_to_users_csv_rsi_column():
    """The user's QQQ CSV carries a Wilder RSI computed with earlier history; once the seed's
    influence has decayed (~100 weeks) the two agree to float32 noise."""
    u = pd.read_csv(
        FIXTURES / "qqq_weekly_user_2026-09-18.csv", encoding="utf-8-sig", parse_dates=["date"]
    ).set_index("date")
    diff = (rsi(u["close"], 14, "wilder") - u["rsi"]).dropna().abs()
    assert diff.iloc[100:].max() < 0.005
    cutler_diff = (rsi(u["close"], 14, "cutler") - u["rsi"]).dropna().abs()
    assert cutler_diff.iloc[100:].mean() > 1.0  # the column is clearly not Cutler's


def test_signal_sma_and_ema():
    r = pd.Series([np.nan, np.nan, 10, 20, 30, 40])
    np.testing.assert_allclose(rsi_signal(r, 3, "sma").iloc[4:], [20, 30])
    ema = rsi_signal(r, 3, "ema")
    assert ema.iloc[:4].isna().all()
    np.testing.assert_allclose(ema.iloc[4:], [20, 30])  # seed 20, then 20 + 0.5 * (40 - 20)
