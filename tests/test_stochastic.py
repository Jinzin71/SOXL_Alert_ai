import numpy as np
import pandas as pd

from soxl_alert.indicators.stochastic import stochastic

H = pd.Series([10.0, 11, 12, 11, 13, 14])
L = pd.Series([8.0, 9, 10, 9, 10, 12])
C = pd.Series([9.0, 10, 11, 10, 12, 13])


def test_hand_computed_sma_of_k():
    out = stochastic(H, L, C, 3, 2, 2, smoothing="sma_of_k", d_method="sma")
    np.testing.assert_allclose(out["fast_k"].iloc[2:], [75, 100 / 3, 75, 80])
    np.testing.assert_allclose(out["k"].iloc[3:], [325 / 6, 325 / 6, 77.5])
    np.testing.assert_allclose(out["d"].iloc[4:], [325 / 6, (325 / 6 + 77.5) / 2])
    assert out["k"].iloc[:3].isna().all() and out["d"].iloc[:4].isna().all()


def test_hand_computed_ratio_of_sums():
    out = stochastic(H, L, C, 3, 2, 2, smoothing="ratio_of_sums", d_method="sma")
    np.testing.assert_allclose(out["k"].iloc[3:], [400 / 7, 400 / 7, 700 / 9])


def test_hand_computed_ema_vendor_form():
    """Meritz form: slow %K = EMA(fast %K), %D = EMA(slow %K); EMA seeded with the SMA."""
    out = stochastic(H, L, C, 3, 2, 2)  # defaults: smoothing="ema", d_method="ema"
    a = 2 / 3  # alpha for span 2
    k3 = (75 + 100 / 3) / 2
    k4 = k3 + a * (75 - k3)
    k5 = k4 + a * (80 - k4)
    np.testing.assert_allclose(out["k"].iloc[3:], [k3, k4, k5])
    d4 = (k3 + k4) / 2
    np.testing.assert_allclose(out["d"].iloc[4:], [d4, d4 + a * (k5 - d4)])
    assert out["k"].iloc[:3].isna().all() and out["d"].iloc[:4].isna().all()


def test_zero_range_left_undefined():
    flat = pd.Series([5.0] * 6)
    out = stochastic(flat, flat, flat, 3, 2, 2)
    assert out["fast_k"].isna().all()


def test_warmup_positions_for_12_5_5(random_ohlcv):
    out = stochastic(random_ohlcv["high"], random_ohlcv["low"], random_ohlcv["close"], 12, 5, 5)
    assert out["k"].first_valid_index() == random_ohlcv.index[12 + 5 - 2]
    assert out["d"].first_valid_index() == random_ohlcv.index[12 + 5 - 2 + 4]
    assert out.dropna().apply(lambda s: s.between(0, 100).all()).all()
