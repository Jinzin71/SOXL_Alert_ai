"""Frozen development store + separate final-OOS store (decision 2026-11-05). Synthetic only."""

import copy
import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest

from soxl_alert.config import load_config
from soxl_alert.data import calendar as cal
from soxl_alert.data.loader import DataSchemaError, load_source
from soxl_alert.data.store import sync_store
from soxl_alert.final import oos as O
from soxl_alert.research.periods import FINAL_EVALUATION_TOKEN, SealedPeriodError

START = pd.Timestamp("2024-01-02")


def checkout(path, dates, scale=1.0, drop=()):
    """A fake SOXL_Alert checkout with SOXL bars and a VIX series."""
    rng = np.random.default_rng(0)
    close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, len(dates)))) * scale
    rows = pd.DataFrame(
        {
            "as_of_date": [d.strftime("%Y-%m-%d") for d in dates],
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 1e6,
            "close_raw": close,
            "source": "t",
            "retrieved_at": "2026-11-04T00:00:00Z",
            "available_at": [f"{d.strftime('%Y-%m-%d')}T21:15:00Z" for d in dates],
        }
    )
    rows = rows[~rows["as_of_date"].isin(drop)]
    for year, part in rows.groupby(rows["as_of_date"].str[:4]):
        p = path / "data" / "store" / "market" / "SOXL" / f"{year}.csv"
        p.parent.mkdir(parents=True, exist_ok=True)
        part.to_csv(p, index=False)
    m = path / "data" / "store" / "macro" / "vix.csv"
    m.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "as_of_date": rows["as_of_date"],
            "value": 20.0,
            "source": "t",
            "retrieved_at": "x",
            "available_at": rows["available_at"],
        }
    ).to_csv(m, index=False)
    return path


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "proj"
    (r / "data").mkdir(parents=True)
    (r / "data" / "manifest.yaml").write_text(
        "sources:\n  soxl_store: {kind: soxl_alert_store, symbol: SOXL}\n"
        "  vix_store: {kind: soxl_alert_store, macro: vix}\n"
    )
    dates = cal.sessions(dt.date(2023, 11, 1), dt.date(2024, 2, 15))
    sync_store(checkout(tmp_path / "dev", dates), r, market=["SOXL"], role="dev")
    # the newer source re-adjusted EVERY price by a tiny factor (as the real upstream did)
    sync_store(checkout(tmp_path / "new", dates, scale=1.000003), r, market=["SOXL"], role="oos")
    return r


@pytest.fixture
def cfg():
    c = copy.deepcopy(load_config())
    c["research"]["oos_evaluated"] = False
    c["features"] = {"primary": "soxl_store", "auxiliary": {"vix": "vix_store"}}
    return c


def test_sealed_load_uses_only_the_development_store(root, cfg):
    f = load_source(root / "data/manifest.yaml", "soxl_store", root, cfg=cfg).frame
    assert f.index.max() < START
    (root / "data" / "store_manifest_oos.json").unlink()  # the OOS store is never touched
    assert load_source(root / "data/manifest.yaml", "soxl_store", root, cfg=cfg).frame.equals(f)


def test_token_load_joins_dev_and_oos_without_propagating_corrections(root, cfg):
    dev = load_source(root / "data/manifest.yaml", "soxl_store", root, cfg=cfg).frame
    full = load_source(
        root / "data/manifest.yaml", "soxl_store", root, cfg=cfg, oos_access=FINAL_EVALUATION_TOKEN
    ).frame
    assert full.index.is_unique and full.index.is_monotonic_increasing
    # development rows come from the frozen store unchanged, despite the OOS store's re-adjustment
    assert full.loc[full.index < START].equals(dev)
    oos_only = full.loc[full.index >= START]
    assert len(oos_only) and oos_only.index.min() == START
    new_src = pd.read_csv(root / "data/raw/soxl_alert_store_oos/market/SOXL/2024.csv")
    assert np.allclose(oos_only["close"].to_numpy(), new_src["close"].to_numpy())


def test_boundary_gap_and_wrong_token_are_refused(tmp_path, cfg):
    r = tmp_path / "proj"
    (r / "data").mkdir(parents=True)
    (r / "data" / "manifest.yaml").write_text(
        "sources:\n  soxl_store: {kind: soxl_alert_store, symbol: SOXL}\n"
    )
    dates = cal.sessions(dt.date(2023, 11, 1), dt.date(2024, 2, 15))
    sync_store(
        checkout(tmp_path / "dev", dates, drop=("2023-12-29",)), r, market=["SOXL"], role="dev"
    )
    sync_store(checkout(tmp_path / "new", dates), r, market=["SOXL"], role="oos")
    with pytest.raises(DataSchemaError, match="boundary"):
        load_source(
            r / "data/manifest.yaml", "soxl_store", r, cfg=cfg, oos_access=FINAL_EVALUATION_TOKEN
        )
    with pytest.raises(SealedPeriodError):
        load_source(r / "data/manifest.yaml", "soxl_store", r, cfg=cfg, oos_access="guess")


def test_extent_metadata_and_boundary(root, cfg):
    e = O.oos_extent(root, cfg)
    assert e["first_row"] == "2024-01-02" and e["boundary_missing_sessions"] == []
    assert e["development_store"]["last_row_before_oos"] == "2023-12-29"
    last = [str(d.date()) for d in cal.sessions(dt.date(2024, 1, 2), dt.date(2024, 2, 15))]
    assert e["last_complete_bar"] == last[-1] and e["last_label_row"] == last[-4]
    assert e["missing_sessions"] == [] and e["auxiliary_cover_last_label_row"]
    assert e["oos_store"]["manifest_sha256"] != e["development_store"]["manifest_sha256"]


def test_dev_store_resync_needs_an_explicit_flag(tmp_path, capsys):
    from soxl_alert.cli import main

    rc = main(["sync-store", "--from", str(tmp_path), "--role", "dev"])
    assert rc == 2 and "frozen" in capsys.readouterr().out


def test_registration_issues_no_phrase_and_reads_no_rows(root, cfg, monkeypatch):
    calls = []
    import soxl_alert.features.dataset as D

    monkeypatch.setattr(D, "build_dataset", lambda *a, **k: calls.append(1))
    card = root / "models" / "registry" / "T7-x" / "card.json"
    card.parent.mkdir(parents=True)
    card.write_text("{}")
    reg = json.loads(O.register(root, cfg, card, "test", use_git=False).read_text())
    assert reg["approval"] == {"issued": False, "phrase_sha256": None, "issued_utc": None}
    assert "approval_phrase" not in reg and calls == []
    assert "data/store_manifest_oos.json" in reg["hashes"]["files"]
    assert reg["oos_period"]["oos_store"]["manifest_sha256"]
