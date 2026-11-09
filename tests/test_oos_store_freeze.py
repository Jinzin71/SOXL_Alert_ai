"""E (decision D11(b), 2026-11-09): the final-OOS store is frozen at its last complete bar.
Synthetic checkouts in tmp_path only; no real store is read or written.

PRE-CHANGE PIN: this version records the behaviour before the freeze is implemented.
"""

import datetime as dt

import pandas as pd
import pytest

from soxl_alert.data import calendar as cal
from soxl_alert.data.store import ROLES, sync_store

FREEZE_LAST_BAR = dt.date(2026, 11, 3)


def checkout(path, last, partial_after=False, macro_last=None):
    """A fake SOXL_Alert checkout with SOXL bars from 2026-10-26 to ``last`` (and a VIX series
    to ``macro_last`` or ``last``). ``partial_after`` adds an open-only bar on the next day."""
    dates = [d.strftime("%Y-%m-%d") for d in cal.sessions(dt.date(2026, 10, 26), last)]
    rows = pd.DataFrame(
        {
            "as_of_date": dates,
            "open": 10.0,
            "high": 11.0,
            "low": 9.0,
            "close": 10.5,
            "volume": 100.0,
            "close_raw": 10.5,
            "source": "t",
            "retrieved_at": "2026-11-09T00:00:00Z",
            "available_at": [f"{d}T21:15:00Z" for d in dates],
        }
    )
    if partial_after:
        nxt = cal.sessions(last + dt.timedelta(days=1), last + dt.timedelta(days=7))[0]
        d = nxt.strftime("%Y-%m-%d")
        rows = pd.concat(
            [
                rows,
                pd.DataFrame(
                    [[d, 11.0, None, None, None, None, None, "t", "x", f"{d}T21:15:00Z"]],
                    columns=rows.columns,
                ),
            ]
        )
    m = path / "data" / "store" / "market" / "SOXL"
    m.mkdir(parents=True, exist_ok=True)
    for year, part in rows.groupby(rows["as_of_date"].str[:4]):
        part.to_csv(m / f"{year}.csv", index=False)
    mdates = [
        d.strftime("%Y-%m-%d") for d in cal.sessions(dt.date(2026, 10, 26), macro_last or last)
    ]
    mac = path / "data" / "store" / "macro"
    mac.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "as_of_date": mdates,
            "value": 20.0,
            "source": "t",
            "retrieved_at": "x",
            "available_at": [f"{d}T21:15:00Z" for d in mdates],
        }
    ).to_csv(mac / "vix.csv", index=False)
    return path


def snapshot(root):
    """Every file under data/ with its bytes and mtime."""
    out = {}
    for p in sorted((root / "data").rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = (p.read_bytes(), p.stat().st_mtime_ns)
    return out


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "proj"
    (r / "data").mkdir(parents=True)
    return r


def store_dates(root, role):
    store_dir, _ = ROLES[role]
    f = root / store_dir / "market" / "SOXL" / "2026.csv"
    return list(pd.read_csv(f, usecols=["as_of_date"])["as_of_date"])


def test_oos_accepts_a_source_ending_on_the_last_frozen_bar(root, tmp_path):
    src = checkout(tmp_path / "src", FREEZE_LAST_BAR)
    m = sync_store(src, root, market=["SOXL"], role="oos")
    assert m["role"] == "oos"
    assert store_dates(root, "oos")[-1] == "2026-11-03"


def test_dev_role_is_not_frozen(root, tmp_path):
    src = checkout(tmp_path / "src", dt.date(2026, 11, 6))
    sync_store(src, root, market=["SOXL"], role="dev")
    assert store_dates(root, "dev")[-1] == "2026-11-06"


def test_oos_resync_replaces_the_store_when_allowed(root, tmp_path):
    sync_store(checkout(tmp_path / "a", dt.date(2026, 10, 30)), root, market=["SOXL"], role="oos")
    sync_store(checkout(tmp_path / "b", FREEZE_LAST_BAR), root, market=["SOXL"], role="oos")
    assert store_dates(root, "oos")[-1] == "2026-11-03"


def test_PRE_CHANGE_oos_copies_bars_after_the_freeze(root, tmp_path):
    """Behaviour before E: rows after 2026-11-03 are copied into the OOS store."""
    src = checkout(tmp_path / "src", dt.date(2026, 11, 4))
    sync_store(src, root, market=["SOXL"], role="oos")
    assert store_dates(root, "oos")[-1] == "2026-11-04"
