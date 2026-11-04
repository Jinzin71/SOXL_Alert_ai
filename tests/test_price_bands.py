import math

import numpy as np
import pandas as pd
import pytest

from soxl_alert.indicators.price_bands import (
    BollingerBand,
    EnvelopeBand,
    VendorFormulaPendingError,
    band_diagnostics,
    make_band,
)


def frame(close):
    c = pd.Series(close, dtype=float)
    return pd.DataFrame({"high": c + 1, "low": c - 1, "close": c})


def test_envelope_hand_computed():
    out = EnvelopeBand(period=3, percent=10).compute(frame([1, 2, 3, 4, 5]))
    np.testing.assert_allclose(out["center"].iloc[2:], [2, 3, 4])
    np.testing.assert_allclose(out["upper"].iloc[2:], [2.2, 3.3, 4.4])
    np.testing.assert_allclose(out["lower"].iloc[2:], [1.8, 2.7, 3.6])
    assert out.iloc[:2].isna().all().all()


def test_envelope_typical_price_source():
    out = EnvelopeBand(period=1, percent=0, source="typical").compute(frame([3.0]))
    assert out["center"].iloc[0] == pytest.approx(3.0)


def test_bollinger_population_vs_sample_std():
    pop = BollingerBand(period=3, k=2).compute(frame([2, 4, 6]))
    sd = math.sqrt(8 / 3)
    assert pop["upper"].iloc[2] == pytest.approx(4 + 2 * sd)
    assert pop["lower"].iloc[2] == pytest.approx(4 - 2 * sd)
    sample = BollingerBand(period=3, k=2, ddof=1).compute(frame([2, 4, 6]))
    assert sample["upper"].iloc[2] == pytest.approx(8.0)


def test_vendor_band_is_pending_not_substituted():
    band = make_band("vendor_e_band")
    assert band.status == "pending"
    with pytest.raises(VendorFormulaPendingError):
        band.compute(frame([1, 2, 3]))


def test_alternatives_are_labelled_as_such():
    assert make_band("envelope").status == "standard_alternative"
    assert make_band("bollinger").status == "standard_alternative"
    with pytest.raises(ValueError):
        make_band("e_band")


def test_diagnostics():
    f = frame([2, 2, 2, 10])
    d = band_diagnostics(f["close"], EnvelopeBand(period=2, percent=10).compute(f))
    assert d["bars"] == 3 and d["share_above_upper"] == pytest.approx(1 / 3)
