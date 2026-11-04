import pandas as pd

from soxl_alert.indicators.price_bands import VendorEBand
from soxl_alert.indicators.rsi import rsi, rsi_signal
from soxl_alert.indicators.stochastic import stochastic
from soxl_alert.indicators.suite import DEFAULT_CHART, chart_indicators


def test_suite_matches_components(random_ohlcv):
    d = random_ohlcv
    out = chart_indicators(d)
    pd.testing.assert_series_equal(out["rsi"], rsi(d["close"], 14, "cutler"), check_names=False)
    pd.testing.assert_series_equal(
        out["rsi_signal"], rsi_signal(rsi(d["close"], 14, "cutler"), 9, "ema"), check_names=False
    )
    st = stochastic(d["high"], d["low"], d["close"], 12, 5, 5, "ema", "ema")
    pd.testing.assert_series_equal(out["sto_k"], st["k"], check_names=False)
    band = VendorEBand().compute(d)
    pd.testing.assert_series_equal(out["e_upper"], band["upper"], check_names=False)
    pd.testing.assert_series_equal(out["ma_20"], out["e_center"], check_names=False)
    assert DEFAULT_CHART["e_band"] == {"period": 20, "upper_percent": 15.0, "lower_percent": 15.0}


def test_warmup_marks_first_usable_bar(random_ohlcv):
    out = chart_indicators(random_ohlcv, warmup_sessions=130)
    assert not out["warm"].iloc[:130].any()
    assert out["warm"].iloc[130:].all()
    short = chart_indicators(random_ohlcv, warmup_sessions=0)
    assert short["warm"].idxmax() == short.drop(columns="warm").dropna().index[0]
