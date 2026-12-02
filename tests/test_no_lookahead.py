"""Every indicator value at bar t must be unchanged when bars after t are removed or rewritten."""

import numpy as np
import pandas as pd
import pytest

from soxl_alert.indicators.moving_average import ema
from soxl_alert.indicators.price_bands import BollingerBand, EnvelopeBand, VendorEBand
from soxl_alert.indicators.rsi import rsi, rsi_signal
from soxl_alert.indicators.stochastic import stochastic
from soxl_alert.indicators.suite import chart_indicators
from soxl_alert.indicators.volume import volume_ratio
from soxl_alert.live import bear_alert as BA


def _bear_states(d):
    """Decision record 38: the bear alert per bar (state code, trigger, hold left, lower band)."""
    st = BA.states([str(x.date()) for x in d.index], d["close"].tolist(), "next")
    code = {"WARMUP": -1, "OFF": 0, "ON": 1}
    return pd.DataFrame(
        {
            "state": [code[x["state"]] for x in st],
            "trigger": [np.nan if x["trigger"] is None else float(x["trigger"]) for x in st],
            "hold": [x["hold_sessions_left"] for x in st],
            "lower": [np.nan if x["lower_band"] is None else x["lower_band"] for x in st],
        },
        index=d.index,
    )


INDICATORS = {
    "rsi_wilder": lambda d: rsi(d["close"], 14, "wilder"),
    "rsi_cutler": lambda d: rsi(d["close"], 14, "cutler"),
    "rsi_ema": lambda d: rsi(d["close"], 14, "ema"),
    "rsi_signal_sma": lambda d: rsi_signal(rsi(d["close"], 14), 9, "sma"),
    "rsi_signal_ema": lambda d: rsi_signal(rsi(d["close"], 14), 9, "ema"),
    "stoch_sma": lambda d: stochastic(d["high"], d["low"], d["close"], 12, 5, 5, "sma_of_k", "sma"),
    "stoch_sums": lambda d: stochastic(
        d["high"], d["low"], d["close"], 12, 5, 5, "ratio_of_sums", "sma"
    ),
    "vendor_e_band": lambda d: VendorEBand().compute(d),
    "envelope": lambda d: EnvelopeBand().compute(d),
    "ema": lambda d: ema(d["close"], 20),
    "stoch_vendor": lambda d: stochastic(d["high"], d["low"], d["close"], 12, 5, 5),
    "chart_suite": lambda d: chart_indicators(d, warmup_sessions=0).drop(columns="warm"),
    "envelope_ema": lambda d: EnvelopeBand(ma="ema").compute(d),
    "bollinger": lambda d: BollingerBand().compute(d),
    "volume_ratio": lambda d: volume_ratio(d["volume"], 20),
    "bear_alert": _bear_states,
}


@pytest.mark.parametrize("name", sorted(INDICATORS))
def test_prefix_invariance(name, random_ohlcv):
    fn = INDICATORS[name]
    full = fn(random_ohlcv)
    for cut in (40, 120, 250):
        part = fn(random_ohlcv.iloc[:cut])
        pd.testing.assert_frame_equal(
            pd.DataFrame(full).iloc[:cut], pd.DataFrame(part), check_names=False, rtol=0, atol=1e-12
        )


@pytest.mark.parametrize("name", sorted(INDICATORS))
def test_future_rewrite_does_not_move_past(name, random_ohlcv):
    fn = INDICATORS[name]
    base = pd.DataFrame(fn(random_ohlcv))
    shocked = random_ohlcv.copy()
    shocked.iloc[200:] = shocked.iloc[200:] * np.linspace(0.3, 3.0, len(shocked) - 200)[:, None]
    moved = pd.DataFrame(fn(shocked))
    pd.testing.assert_frame_equal(base.iloc[:200], moved.iloc[:200], check_names=False, atol=1e-12)
