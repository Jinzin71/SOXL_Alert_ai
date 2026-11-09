"""E (decision D11(b), 2026-11-09): the final-OOS store is frozen at its last complete bar.
Synthetic checkouts in tmp_path only; no real store is read or written.

The pre-change pin (commit 345638c) asserted that rows after 2026-11-03 were copied; that test
is replaced below by the refusal tests. The other three pinned tests are unchanged.
"""

import datetime as dt

import pandas as pd
import pytest

from soxl_alert.data import calendar as cal
from soxl_alert.data.store import OOS_FREEZE_LAST_BAR, ROLES, OOSStoreFrozen, sync_store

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


def test_freeze_constant():
    assert OOS_FREEZE_LAST_BAR == FREEZE_LAST_BAR


def test_oos_refuses_a_bar_after_the_freeze_and_says_why(root, tmp_path):
    src = checkout(tmp_path / "src", dt.date(2026, 11, 4))
    with pytest.raises(OOSStoreFrozen) as e:
        sync_store(src, root, market=["SOXL"], role="oos")
    msg = str(e.value)
    assert "frozen at 2026-11-03" in msg and "D11(b)" in msg
    assert "first 2026-11-04 in market/SOXL/2026.csv" in msg
    assert "nothing was copied, removed or written" in msg


def test_boundary_11_03_allowed_11_04_refused(root, tmp_path):
    sync_store(checkout(tmp_path / "a", dt.date(2026, 11, 3)), root, market=["SOXL"], role="oos")
    with pytest.raises(OOSStoreFrozen):
        sync_store(
            checkout(tmp_path / "b", dt.date(2026, 11, 4)), root, market=["SOXL"], role="oos"
        )
    assert store_dates(root, "oos")[-1] == "2026-11-03"


@pytest.mark.parametrize(
    "kw",
    [
        {"last": dt.date(2026, 11, 6)},
        {"last": FREEZE_LAST_BAR, "partial_after": True},  # an open-only bar on 2026-11-04
        {"last": FREEZE_LAST_BAR, "macro_last": dt.date(2026, 11, 4)},  # only VIX is newer
        {"last": dt.date(2027, 1, 5)},  # a whole newer yearly file
    ],
)
def test_refusal_leaves_an_existing_store_byte_identical(root, tmp_path, kw):
    sync_store(checkout(tmp_path / "a", FREEZE_LAST_BAR), root, market=["SOXL"], role="oos")
    sync_store(checkout(tmp_path / "d", dt.date(2026, 11, 6)), root, market=["SOXL"], role="dev")
    before = snapshot(root)
    with pytest.raises(OOSStoreFrozen):
        sync_store(checkout(tmp_path / "b", **kw), root, market=["SOXL"], role="oos")
    assert snapshot(root) == before


def test_refusal_creates_nothing_when_no_store_exists(root, tmp_path):
    with pytest.raises(OOSStoreFrozen):
        sync_store(
            checkout(tmp_path / "b", dt.date(2026, 11, 4)), root, market=["SOXL"], role="oos"
        )
    assert snapshot(root) == {}


def test_cli_prints_the_reason_and_returns_2(tmp_path, capsys, monkeypatch):
    import soxl_alert.cli as cli

    root = tmp_path / "proj"
    (root / "data").mkdir(parents=True)
    monkeypatch.setattr(cli, "PROJECT_ROOT", root)
    src = checkout(tmp_path / "src", dt.date(2026, 11, 4))
    rc = cli.main(["sync-store", "--from", str(src), "--role", "oos", "--symbols", "SOXL"])
    out = capsys.readouterr().out
    assert rc == 2 and out.startswith("refused:") and "frozen at 2026-11-03" in out
    assert snapshot(root) == {}


def test_default_role_of_the_cli_is_oos_and_is_frozen(tmp_path, capsys, monkeypatch):
    import soxl_alert.cli as cli

    root = tmp_path / "proj"
    (root / "data").mkdir(parents=True)
    monkeypatch.setattr(cli, "PROJECT_ROOT", root)
    src = checkout(tmp_path / "src", dt.date(2026, 11, 4))
    assert cli.main(["sync-store", "--from", str(src), "--symbols", "SOXL"]) == 2
    assert "frozen" in capsys.readouterr().out and snapshot(root) == {}
