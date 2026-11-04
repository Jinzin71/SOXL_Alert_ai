import numpy as np
import pandas as pd

from soxl_alert.indicators.volume import volume_ratio, volume_sma


def test_including_and_excluding_today():
    v = pd.Series([10.0, 20, 30, 40])
    np.testing.assert_allclose(volume_sma(v, 2).iloc[1:], [15, 25, 35])
    np.testing.assert_allclose(volume_sma(v, 2, include_current=False).iloc[2:], [15, 25])
    np.testing.assert_allclose(volume_ratio(v, 2).iloc[1:], [20 / 15, 30 / 25, 40 / 35])


def test_zero_volume_window_gives_nan_not_inf():
    r = volume_ratio(pd.Series([0.0, 0.0, 5.0]), 2)
    assert np.isnan(r.iloc[1]) and np.isfinite(r.iloc[2])
