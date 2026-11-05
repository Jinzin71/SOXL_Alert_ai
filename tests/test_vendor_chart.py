"""The chart set reproduces the user's Meritz MTS screenshot (SOXL daily, 2026-03-20..08-20)."""

import pytest
from conftest import MANIFEST, ROOT, raw_available

from soxl_alert.data.loader import load_source
from soxl_alert.reports import vendor_chart_check as vc

pytest.importorskip("PIL")


def _sealed() -> bool:
    """The screenshot window (2026-03-20..08-20) lies in the final OOS period; while that period
    is sealed the loader withholds those rows and this check does not run. User decision
    2026-11-05 (option a): run it only after the final OOS evaluation, as a separate diagnostic that
    never feeds the OOS verdict, the model or the thresholds."""
    from soxl_alert.config import load_config
    from soxl_alert.research.periods import seal_cutoff

    cut = seal_cutoff(load_config())
    return cut is not None and cut <= __import__("pandas").Timestamp("2026-03-20")


pytestmark = [
    pytest.mark.needs_raw_data,
    pytest.mark.skipif(
        not raw_available("soxl_daily_user_2026-09-18.csv"), reason="raw data not present"
    ),
    pytest.mark.skipif(_sealed(), reason="screenshot window is inside the sealed final OOS period"),
    pytest.mark.skipif(
        __import__("os").environ.get("SOXL_RUN_MTS_DIAGNOSTIC") != "1",
        reason="MTS screenshot check is a separate post-OOS diagnostic, run only on request "
        "(SOXL_RUN_MTS_DIAGNOSTIC=1); never used for the OOS verdict, model or thresholds",
    ),
]


@pytest.fixture(scope="module")
def result():
    return vc.run(load_source(MANIFEST, "soxl_user_daily", ROOT).frame)


def test_printed_values_match(result):
    lab = result["labels"]
    assert lab["close (chart 122.2100)"] == 122.21
    assert lab["change % (chart 1.22)"] == 1.22
    assert lab["volume K (chart 50,501K)"] == 50501
    assert lab["window high (chart 302.0000 on 26.06.22)"] == 302.0
    assert lab["window low (chart 39.5200 on 26.03.30)"] == 39.52
    assert 53.5 <= lab["RSI cutler (chart 53.5x)"] < 53.6
    assert round(lab["Sto %K EMA (chart 38.32)"], 2) == 38.32


@pytest.mark.parametrize(
    "line,vendor,max_err,others_min",
    [
        ("e_upper", "SMA20 x 1.15 (vendor)", 0.5, 3.0),  # USD
        ("e_lower", "SMA20 x 0.85 (vendor)", 0.5, 3.0),
        ("rsi", "cutler (vendor)", 1.0, 3.0),  # points
        ("rsi_signal", "EMA9 of cutler (vendor)", 1.0, 1.0),
        ("sto_k", "EMA5 (vendor)", 1.0, 3.0),
        ("sto_d", "EMA5 of EMA-%K (vendor)", 1.0, 3.0),
    ],
)
def test_vendor_formula_fits_and_alternatives_do_not(result, line, vendor, max_err, others_min):
    errs = result["errors"][line]
    assert errs["bars_read"] >= 75
    assert errs[vendor]["median_abs"] < max_err
    for name, e in errs.items():
        if name not in ("bars_read", vendor):
            assert e["median_abs"] > others_min, name
