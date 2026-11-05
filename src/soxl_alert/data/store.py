"""Read the user's SOXL_Alert data store (github.com/Jinzin71/SOXL_Alert, ``data/store/``).

That repository's GitHub Actions ingest Yahoo daily bars every evening and commit them as
``market/<SYMBOL>/<YYYY>.csv`` with point-in-time columns::

    as_of_date, open, high, low, close, volume, close_raw, source, retrieved_at, available_at

- open/high/low/close are Yahoo's split- AND dividend-adjusted values as of ``retrieved_at``;
  ``close_raw`` is the as-traded close. The adjustment basis moves whenever a new distribution is
  paid, so a re-sync can change every historical adjusted price by a constant factor.
- ``available_at`` is when the bar became knowable (about 15 minutes after the close).
- An intraday run stores today's bar with only ``open``: such partial bars are excluded here and
  reported, never filled.

``sync_store`` copies the needed files into ``data/raw/soxl_alert_store/`` (gitignored) and writes
``data/store_manifest.json`` (committed): source commit, sync time and every file's sha256, so a
later run can prove it reads exactly what was synced. Nothing is downloaded here: point it at a
local checkout (``git clone --depth 1 https://github.com/Jinzin71/SOXL_Alert``).
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

from soxl_alert.data.loader import DataSchemaError, OhlcvData, SourceMeta, file_sha256

STORE_DIR = Path("data/raw/soxl_alert_store")
STORE_MANIFEST = Path("data/store_manifest.json")
# Final-OOS store (user decision 2026-11-05): the development store above stays frozen at the
# commit the model was trained on; rows from the final-OOS start come from this separate store.
OOS_STORE_DIR = Path("data/raw/soxl_alert_store_oos")
OOS_STORE_MANIFEST = Path("data/store_manifest_oos.json")
ROLES = {"dev": (STORE_DIR, STORE_MANIFEST), "oos": (OOS_STORE_DIR, OOS_STORE_MANIFEST)}
MARKET_COLUMNS = ("open", "high", "low", "close", "volume")
STORE_ADJUSTMENT = (
    "Yahoo split- and dividend-adjusted OHLC as of retrieved_at (basis moves with each new "
    "distribution); close_raw is the as-traded close"
)


def _git_head(path: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(path), "log", "-1", "--format=%H %cI"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() or None


def sync_store(
    source_repo: Path,
    root: Path,
    market: list[str] | None = None,
    macro: list[str] | None = None,
    role: str = "dev",
) -> dict:
    """Copy market/macro CSVs from a SOXL_Alert checkout and write the store manifest.
    ``role`` "dev" = the frozen development store, "oos" = the final-OOS store."""
    store_dir, manifest_rel = ROLES[role]
    src = Path(source_repo) / "data" / "store"
    if not (src / "market").is_dir():
        raise DataSchemaError(
            f"{source_repo} does not look like a SOXL_Alert checkout (no data/store/market)"
        )
    dest = Path(root) / store_dir
    market = market or sorted(p.name for p in (src / "market").iterdir() if p.is_dir())
    macro = macro or ["vix"]
    files: dict[str, dict] = {}
    for sym in market:
        sym_src = src / "market" / sym
        if not sym_src.is_dir():
            raise DataSchemaError(f"symbol {sym} not in the store")
        for f in sorted(sym_src.glob("*.csv")):
            rel = Path("market") / sym / f.name
            files[str(rel)] = {}
    for name in macro:
        rel = Path("macro") / f"{name}.csv"
        if not (src / rel).exists():
            raise DataSchemaError(f"macro series {name} not in the store")
        files[str(rel)] = {}
    if dest.exists():
        shutil.rmtree(dest)
    for rel in files:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, dest / rel)
        files[rel] = {"sha256": file_sha256(dest / rel)}
    upstream = {}
    if (src / "manifest.json").exists():
        upstream = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    manifest = {
        "source_repository": "github.com/Jinzin71/SOXL_Alert",
        "source_commit": _git_head(Path(source_repo)),
        "synced_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "store_dir": str(store_dir),
        "role": role,
        "adjustment": STORE_ADJUSTMENT,
        "upstream_market_status": upstream.get("datasets", {}).get("market", {}),
        "files": files,
    }
    path = Path(root) / manifest_rel
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def _read_manifest(root: Path, role: str = "dev") -> dict:
    path = Path(root) / ROLES[role][1]
    if not path.exists():
        raise DataSchemaError(
            f"{path} missing: run `soxl-alert sync-store --from <SOXL_Alert checkout>`"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _verified(root: Path, manifest: dict, rel: str) -> Path:
    path = Path(root) / manifest["store_dir"] / rel
    if not path.exists():
        raise DataSchemaError(f"{path} missing: re-run sync-store")
    expected = manifest["files"].get(rel, {}).get("sha256")
    if expected != file_sha256(path):
        raise DataSchemaError(f"{path} does not match data/store_manifest.json; re-run sync-store")
    return path


def _read_window(path: Path, before: pd.Timestamp | None, since: pd.Timestamp | None):
    """Read a store CSV keeping rows with since <= date < before. Rows outside the window are
    skipped BEFORE their values are parsed: only the date column is read to find them (sealed
    final-OOS rows never reach the returned frame)."""
    if before is None and since is None:
        return pd.read_csv(path)
    dates = pd.read_csv(path, usecols=["as_of_date"], dtype=str)["as_of_date"]
    hi = before.strftime("%Y-%m-%d") if before is not None else None
    lo = since.strftime("%Y-%m-%d") if since is not None else None
    drop = {
        i + 1
        for i, d in enumerate(dates)
        if (hi is not None and d >= hi) or (lo is not None and d < lo)
    }
    return pd.read_csv(path, skiprows=lambda i: i in drop)


def _year_of(rel: str) -> int | None:
    stem = Path(rel).stem
    return int(stem) if stem.isdigit() else None


def load_store_market(
    root: Path,
    symbol: str,
    source_id: str | None = None,
    before: pd.Timestamp | None = None,
    since: pd.Timestamp | None = None,
    role: str = "dev",
) -> OhlcvData:
    """All years of one symbol, verified against the store manifest. Partial bars are excluded.
    ``before`` withholds rows dated on or after it; later yearly files are not opened."""
    manifest = _read_manifest(root, role)
    rels = sorted(r for r in manifest["files"] if Path(r).parts[:2] == ("market", symbol))
    if before is not None:
        rels = [r for r in rels if _year_of(r) is None or _year_of(r) <= before.year]
    if since is not None:
        rels = [r for r in rels if _year_of(r) is None or _year_of(r) >= since.year]
    if not rels:
        raise DataSchemaError(f"symbol {symbol} was not synced")
    raw = pd.concat(
        [_read_window(_verified(root, manifest, r), before, since) for r in rels], ignore_index=True
    )
    missing = [c for c in ("as_of_date", *MARKET_COLUMNS, "available_at") if c not in raw]
    if missing:
        raise DataSchemaError(f"{symbol}: store files lack columns {missing}")
    raw.index = pd.DatetimeIndex(pd.to_datetime(raw["as_of_date"], format="%Y-%m-%d"), name="date")
    partial = raw[list(MARKET_COLUMNS)].isna().any(axis=1)
    frame = raw.loc[~partial, list(MARKET_COLUMNS) + ["close_raw"]].astype(float)
    frame["available_at"] = pd.to_datetime(raw.loc[~partial, "available_at"], utc=True)
    order = "ascending" if frame.index.is_monotonic_increasing else "unordered"
    meta = SourceMeta(
        source_id=source_id or f"store_{symbol.lower()}",
        path=f"{manifest['store_dir']}/market/{symbol}/*.csv",
        sha256=file_sha256(Path(root) / ROLES[role][1]),
        origin=f"SOXL_Alert data store ({manifest['source_repository']} "
        f"@ {manifest['source_commit']}), "
        f"source={','.join(sorted(raw['source'].dropna().unique()))}",
        retrieved=",".join(sorted(raw["retrieved_at"].dropna().unique()))[:80],
        timezone="America/New_York (dates); available_at in UTC",
        adjustment=STORE_ADJUSTMENT,
        date_format="yyyy-MM-dd",
        file_order=order,
        rows=len(frame),
        first_date=frame.index[0].date().isoformat(),
        last_date=frame.index[-1].date().isoformat(),
        columns=tuple(frame.columns),
        manifest_sha256_ok=True,
        excluded_partial=tuple(d.date().isoformat() for d in raw.index[partial]),
    )
    return OhlcvData(frame=frame.sort_index(kind="stable"), meta=meta)


def load_store_macro(
    root: Path,
    name: str,
    source_id: str | None = None,
    before: pd.Timestamp | None = None,
    since: pd.Timestamp | None = None,
    role: str = "dev",
) -> OhlcvData:
    """A macro series (e.g. vix) as a close-only frame; window as in ``load_store_market``."""
    manifest = _read_manifest(root, role)
    rel = str(Path("macro") / f"{name}.csv")
    raw = _read_window(_verified(root, manifest, rel), before, since)
    raw.index = pd.DatetimeIndex(pd.to_datetime(raw["as_of_date"], format="%Y-%m-%d"), name="date")
    empty = raw["value"].isna()
    frame = pd.DataFrame({"close": raw.loc[~empty, "value"].astype(float)})
    frame["available_at"] = pd.to_datetime(raw.loc[~empty, "available_at"], utc=True)
    meta = SourceMeta(
        source_id=source_id or f"store_{name}",
        path=f"{manifest['store_dir']}/{rel}",
        sha256=manifest["files"][rel]["sha256"],
        origin=f"SOXL_Alert data store, source={','.join(sorted(raw['source'].dropna().unique()))}",
        retrieved=",".join(sorted(raw["retrieved_at"].dropna().unique()))[:80],
        timezone="America/New_York (dates); available_at in UTC",
        adjustment="index level, no adjustment",
        date_format="yyyy-MM-dd",
        file_order="ascending" if frame.index.is_monotonic_increasing else "unordered",
        rows=len(frame),
        first_date=frame.index[0].date().isoformat(),
        last_date=frame.index[-1].date().isoformat(),
        columns=tuple(frame.columns),
        manifest_sha256_ok=True,
        excluded_partial=tuple(d.date().isoformat() for d in raw.index[empty]),
    )
    return OhlcvData(frame=frame.sort_index(kind="stable"), meta=meta)
