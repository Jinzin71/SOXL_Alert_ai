import json

import pandas as pd
import pytest
from conftest import ROOT

from soxl_alert.data.loader import DataSchemaError
from soxl_alert.data.store import STORE_MANIFEST, load_store_macro, load_store_market, sync_store
from soxl_alert.data.validation import validate_ohlcv

HEADER = "as_of_date,open,high,low,close,volume,close_raw,source,retrieved_at,available_at\n"
RET = "2026-11-03T20:36:43+00:00"


def fake_checkout(tmp_path, rows_2026: str, early: bool = False):
    repo = tmp_path / "SOXL_Alert"
    m = repo / "data" / "store" / "market" / "SOXL"
    m.mkdir(parents=True)
    avail = "2026-10-29T12:00:00+00:00" if early else "2026-10-29T20:15:00+00:00"
    (m / "2026.csv").write_text(
        HEADER + f"2026-10-29,10,11,9,10.5,100,10.6,yahoo,{RET},{avail}\n" + rows_2026,
        encoding="utf-8",
    )
    macro = repo / "data" / "store" / "macro"
    macro.mkdir(parents=True)
    (macro / "vix.csv").write_text(
        "as_of_date,value,source,retrieved_at,available_at\n"
        f"2026-10-29,19.0,Yahoo:^VIX,{RET},2026-10-29T20:30:00+00:00\n",
        encoding="utf-8",
    )
    return repo


PARTIAL = f"2026-10-30,11,,,,,,yahoo,{RET},2026-10-30T20:15:00+00:00\n"


def test_sync_and_load_excludes_partial_bar(tmp_path):
    repo = fake_checkout(tmp_path, PARTIAL)
    root = tmp_path / "proj"
    root.mkdir()
    manifest = sync_store(repo, root)
    assert set(manifest["files"]) == {"market/SOXL/2026.csv", "macro/vix.csv"}
    assert json.loads((root / STORE_MANIFEST).read_text())["files"]
    d = load_store_market(root, "SOXL")
    assert list(d.frame.index) == [pd.Timestamp("2026-10-29")]
    assert d.meta.excluded_partial == ("2026-10-30",)
    assert d.frame["close_raw"].iloc[0] == 10.6
    rep = validate_ohlcv(d)
    assert rep.ok and "partial_bars_excluded" in rep.codes("WARNING")
    assert load_store_macro(root, "vix").frame["close"].iloc[0] == 19.0


def test_modified_file_is_refused(tmp_path):
    repo = fake_checkout(tmp_path, "")
    root = tmp_path / "proj"
    root.mkdir()
    sync_store(repo, root)
    f = root / "data/raw/soxl_alert_store/market/SOXL/2026.csv"
    f.write_text(f.read_text() + "\n")
    with pytest.raises(DataSchemaError, match="does not match"):
        load_store_market(root, "SOXL")


def test_availability_before_close_is_a_leak(tmp_path):
    repo = fake_checkout(tmp_path, "", early=True)  # 12:00 UTC = 08:00 ET, before any close
    root = tmp_path / "proj"
    root.mkdir()
    sync_store(repo, root)
    rep = validate_ohlcv(load_store_market(root, "SOXL"))
    assert "available_before_close" in rep.codes("ERROR")


def test_not_a_checkout(tmp_path):
    with pytest.raises(DataSchemaError, match="SOXL_Alert checkout"):
        sync_store(tmp_path, tmp_path)


@pytest.mark.skipif(not (ROOT / STORE_MANIFEST).exists(), reason="store not synced")
@pytest.mark.needs_raw_data
def test_synced_soxl_store_is_clean():
    d = load_store_market(ROOT, "SOXL")
    rep = validate_ohlcv(d)
    assert rep.ok, [i for i in rep.issues if i.severity == "ERROR"]
    assert "missing_sessions" not in rep.codes()
    assert d.meta.first_date == "2010-03-11"
