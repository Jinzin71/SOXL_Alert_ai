from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
MANIFEST = ROOT / "data" / "manifest.yaml"


def raw_available(*names: str) -> bool:
    return all((ROOT / "data" / "raw" / n).exists() for n in names)


@pytest.fixture
def random_ohlcv() -> pd.DataFrame:
    """Deterministic synthetic OHLCV on NYSE-like business days (for structural tests only)."""
    rng = np.random.default_rng(7)
    n = 300
    idx = pd.bdate_range("2020-01-02", periods=n, name="date")
    close = 50 * np.exp(np.cumsum(rng.normal(0, 0.04, n)))
    open_ = close * np.exp(rng.normal(0, 0.01, n))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.03, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.03, n))
    vol = rng.integers(1_000_000, 50_000_000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx
    )
