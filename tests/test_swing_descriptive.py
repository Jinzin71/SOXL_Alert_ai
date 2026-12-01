"""Swing conditions, descriptive report (decision record 37): thinning, the moving-block resample,
the interval arithmetic, and (with the raw stores) the sealed development period."""

import json

import numpy as np
import pytest
from conftest import ROOT, raw_available

from soxl_alert.reports import swing_descriptive as S


def test_thinning_keeps_days_h_apart_from_the_front():
    m = np.zeros(30, bool)
    m[[2, 3, 4, 9, 10, 20, 21]] = True
    assert S.thin(m, 5).tolist() == [2, 9, 20]
    assert S.thin(m, 1).tolist() == [2, 3, 4, 9, 10, 20, 21]
    assert S.thin(np.zeros(5, bool), 5).tolist() == []


def test_block_resample_is_non_circular_and_of_length_n():
    idx = S.block_indices(103, 20, 50, np.random.default_rng(1))
    assert idx.shape == (50, 103)
    assert idx.min() >= 0 and idx.max() <= 102
    # inside a block the rows are consecutive (no wrap from the end to the start)
    assert (np.diff(idx[:, :20], axis=1) == 1).all()


def test_interval_of_a_group_mean_minus_the_all_days_mean():
    rng = np.random.default_rng(3)
    r = rng.normal(0, 0.01, 2000)
    m = np.zeros(2000, bool)
    m[::10] = True
    r[m] += 0.05  # a clear difference
    idx = S.block_indices(len(r), 20, 500, np.random.default_rng(4))
    c = S.diff_ci(m, r, idx)
    assert c["diff"] == pytest.approx(r[m].mean() - r.mean(), abs=1e-5)
    assert c["lo"] > 0 and not c["zero_inside"]
    flat = S.diff_ci(m, rng.normal(0, 0.01, 2000), idx)
    assert flat["zero_inside"]  # no difference: the interval holds zero
    d = S.describe(np.array([0.1, -0.2, np.nan, 0.3]))
    assert d == {"n": 3, "mean": 0.06667, "median": 0.1, "up_share": 0.6667}


@pytest.mark.skipif(not raw_available(), reason="raw stores not present")
def test_the_report_reads_development_rows_only_and_matches_its_json():
    from soxl_alert.config import load_config

    res = S.compute(ROOT, load_config())
    dev, ref = res["periods"]
    assert dev["first"] >= "2010-01-01" and dev["last"] <= "2023-12-31"
    assert ref["first"] >= "2024-01-02"
    assert sum(dev["rows"][f"count_{k}"] for k in range(4)) == dev["rows"]["all"]
    saved = json.loads((ROOT / S.OUT).read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(res))  # the committed JSON is this run's output
