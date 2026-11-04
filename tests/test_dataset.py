"""Real-data Phase 2 dataset checks (skipped when the store is not synced)."""

import pandas as pd
import pytest
from conftest import ROOT

from soxl_alert.config import load_config
from soxl_alert.data.store import STORE_MANIFEST
from soxl_alert.features.dataset import build_dataset, frame_sha256

pytestmark = [
    pytest.mark.needs_raw_data,
    pytest.mark.skipif(not (ROOT / STORE_MANIFEST).exists(), reason="store not synced"),
]


@pytest.fixture(scope="module")
def ds():
    return build_dataset(load_config())


def test_deterministic(ds):
    again = build_dataset(load_config())
    assert frame_sha256(ds.features) == frame_sha256(again.features)
    assert frame_sha256(ds.labels.loc[ds.dev_mask]) == frame_sha256(
        again.labels.loc[again.dev_mask]
    )


def test_no_availability_violations(ds):
    late = ds.violations[ds.violations["issue"] == "available after decision time"]
    assert late.empty, late.head()


def test_development_rows_never_touch_oos(ds):
    oos = pd.Timestamp(ds.periods.final_oos_start)
    dev = ds.labels.loc[ds.dev_mask]
    assert dev.index.max() < oos
    t1_cols = [c for c in dev.columns if c.endswith("__t1")]
    assert (dev[t1_cols].max(axis=1) < oos).all()
    assert dev.notna().any(axis=1).all()


def test_market_features_complete_in_development(ds):
    f = ds.features.loc[ds.dev_mask]
    market = [s.name for s in ds.specs if s.group == "market"]
    assert f[market].isna().sum().sum() == 0
