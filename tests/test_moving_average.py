import numpy as np
import pandas as pd

from soxl_alert.indicators.moving_average import ema, sma


def test_ema_seeded_with_sma_after_leading_nans():
    x = pd.Series([np.nan, 2.0, 4.0, 6.0, 10.0])
    out = ema(x, 3)  # alpha 0.5; seed = mean(2, 4, 6) at index 3
    assert out.iloc[:3].isna().all()
    np.testing.assert_allclose(out.iloc[3:], [4.0, 7.0])


def test_ema_skips_interior_nan_without_inventing_a_value():
    x = pd.Series([1.0, 1.0, np.nan, 3.0])
    out = ema(x, 2)  # seed 1.0 at index 1; NaN bar stays NaN; then 1 + 2/3 * (3 - 1)
    assert np.isnan(out.iloc[2])
    np.testing.assert_allclose(out.iloc[3], 1 + 2 / 3 * 2)


def test_ema_converges_to_pandas_ewm():
    x = pd.Series(np.random.default_rng(1).normal(size=400).cumsum())
    gap = (ema(x, 5) - x.ewm(span=5, adjust=False).mean()).abs()
    assert gap.iloc[60:].max() < 1e-9  # seeding differs only at the start


def test_sma():
    np.testing.assert_allclose(sma(pd.Series([1.0, 2, 3, 4]), 2).iloc[1:], [1.5, 2.5, 3.5])
