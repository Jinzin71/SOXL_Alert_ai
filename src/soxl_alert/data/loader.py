"""Load daily OHLCV CSV files with schema validation and recorded provenance.

Design rules:
- Columns are found by name (case-insensitive aliases), never by position.
- A UTF-8 byte-order mark is stripped (Excel and Google Sheets write one).
- Slash/dot dates are only accepted when the file itself settles day-first vs month-first:
  some first field > 12 means day-first, some second field > 12 means month-first. A file that
  never settles it is refused rather than guessed (a wrong guess silently re-dates every row).
- Any unparseable date or price fails the whole file with the offending row numbers.
- The returned frame is sorted ascending; the file's own order is recorded in the metadata so the
  validation report can state it.
- Nothing is filled, dropped or repaired here. Validation reports problems; it does not hide them.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import pandas as pd
import yaml

from soxl_alert.live.guard import refuse_live_path

COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "timestamp", "datetime", "time", "날짜", "일자"),
    "open": ("open", "시가"),
    "high": ("high", "고가"),
    "low": ("low", "저가"),
    "close": ("close", "종가"),
    "adj_close": ("adj close", "adj_close", "adjclose", "adjusted close", "adjusted_close"),
    "volume": ("volume", "거래량"),
}
PRICE_COLUMNS = ("open", "high", "low", "close", "adj_close")


class DataSchemaError(ValueError):
    """The file cannot be read as the expected schema. The message says what to fix."""


@dataclass(frozen=True)
class SourceMeta:
    source_id: str
    path: str
    sha256: str
    origin: str = "unknown"
    retrieved: str = "unknown"
    timezone: str = "America/New_York"
    adjustment: str = "unknown"
    date_format: str = "unknown"
    file_order: str = "unknown"  # ascending | descending | unordered
    rows: int = 0
    first_date: str | None = None
    last_date: str | None = None
    columns: tuple[str, ...] = field(default_factory=tuple)
    manifest_sha256_ok: bool | None = None
    excluded_partial: tuple[str, ...] = ()  # rows dropped as incomplete bars (dates)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class OhlcvData:
    frame: pd.DataFrame  # DatetimeIndex "date" ascending; columns subset of COLUMN_ALIASES keys
    meta: SourceMeta


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _map_columns(raw_columns: list[str]) -> dict[str, str]:
    """raw column name -> canonical name."""
    mapping: dict[str, str] = {}
    lowered = {c: c.strip().lower() for c in raw_columns}
    for canonical, aliases in COLUMN_ALIASES.items():
        hits = [c for c, low in lowered.items() if low in aliases]
        if len(hits) > 1:
            raise DataSchemaError(f"Column '{canonical}' matches several headers: {hits}")
        if hits:
            mapping[hits[0]] = canonical
    return mapping


_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SEP = re.compile(r"^(\d{1,2})[/.](\d{1,2})[/.](\d{4})$")


def parse_dates(values: pd.Series) -> tuple[pd.DatetimeIndex, str]:
    """Parse a column of date strings. Returns (dates, format description)."""
    text = values.astype(str).str.strip()
    if text.map(lambda s: bool(_ISO.match(s))).all():
        parsed = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
        fmt = "yyyy-MM-dd"
    else:
        parts = text.str.extract(_SEP)
        bad = parts[0].isna()
        if bad.any():
            rows = (bad[bad].index + 2).tolist()[:10]  # +2: header + 1-based
            raise DataSchemaError(
                f"Unrecognised date format on file rows {rows} (e.g. '{text[bad].iloc[0]}'). "
                "Use yyyy-MM-dd."
            )
        first = parts[0].astype(int)
        second = parts[1].astype(int)
        day_first = (first > 12).any()
        month_first = (second > 12).any()
        if day_first and month_first:
            raise DataSchemaError("Dates contradict themselves: both fields exceed 12 somewhere.")
        if not day_first and not month_first:
            raise DataSchemaError(
                "Date order is ambiguous (no field ever exceeds 12): cannot tell dd/MM from "
                "MM/dd. Re-export the file with yyyy-MM-dd dates."
            )
        day, month = (first, second) if day_first else (second, first)
        parsed = pd.to_datetime(
            pd.DataFrame({"year": parts[2].astype(int), "month": month, "day": day}),
            errors="coerce",
        )
        fmt = "dd/MM/yyyy" if day_first else "MM/dd/yyyy"
    if parsed.isna().any():
        bad = parsed.isna()
        rows = (bad[bad].index + 2).tolist()[:10]
        raise DataSchemaError(f"Invalid calendar dates on file rows {rows}.")
    return pd.DatetimeIndex(parsed, name="date"), fmt


def _file_order(index: pd.DatetimeIndex) -> str:
    if index.is_monotonic_increasing:
        return "ascending"
    if index.is_monotonic_decreasing:
        return "descending"
    return "unordered"


def load_ohlcv(
    path: str | Path,
    *,
    source_id: str | None = None,
    required: tuple[str, ...] = ("date", "open", "high", "low", "close", "volume"),
    manifest_entry: dict | None = None,
) -> OhlcvData:
    """Read one daily CSV file. ``required`` lists canonical columns that must be present."""
    path = Path(path)
    if not path.exists():
        raise DataSchemaError(f"Data file not found: {path}")
    raw = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    mapping = _map_columns(list(raw.columns))
    missing = [c for c in required if c not in mapping.values()]
    if missing:
        raise DataSchemaError(
            f"{path.name}: missing required column(s) {missing}; found headers {list(raw.columns)}"
        )
    raw = raw[list(mapping)].rename(columns=mapping)
    if raw.empty:
        raise DataSchemaError(f"{path.name}: no data rows")

    dates, fmt = parse_dates(raw["date"])
    frame = pd.DataFrame(index=dates)
    for col in [c for c in COLUMN_ALIASES if c != "date" and c in raw.columns]:
        values = pd.to_numeric(raw[col].str.strip().replace("", pd.NA), errors="coerce")
        bad = values.isna() & (raw[col].str.strip() != "")
        if bad.any():
            rows = (bad[bad].index + 2).tolist()[:10]
            raise DataSchemaError(f"{path.name}: non-numeric '{col}' on file rows {rows}")
        frame[col] = values.to_numpy(dtype="float64")
    order = _file_order(frame.index)
    frame = frame.sort_index(kind="stable")

    sha = file_sha256(path)
    entry = manifest_entry or {}
    expected = entry.get("sha256")
    meta = SourceMeta(
        source_id=source_id or path.stem,
        path=str(path),
        sha256=sha,
        origin=entry.get("origin", "unknown"),
        retrieved=str(entry.get("retrieved", "unknown")),
        timezone=entry.get("timezone", "America/New_York"),
        adjustment=entry.get("adjustment", "unknown"),
        date_format=fmt,
        file_order=order,
        rows=len(frame),
        first_date=frame.index[0].date().isoformat(),
        last_date=frame.index[-1].date().isoformat(),
        columns=tuple(frame.columns),
        manifest_sha256_ok=None if expected is None else (expected == sha),
    )
    return OhlcvData(frame=frame, meta=meta)


def load_manifest(path: str | Path) -> dict[str, dict]:
    with open(path, encoding="utf-8") as fh:
        doc = yaml.safe_load(fh) or {}
    return doc.get("sources", {})


def load_source(
    manifest_path: str | Path,
    source_id: str,
    root: str | Path = ".",
    *,
    cfg: dict | None = None,
    oos_access: str | None = None,
    last_bar: dt.date | None = None,
) -> OhlcvData:
    """Load a manifest source; required columns follow the manifest's ``columns`` list.

    Sealed by default: rows on or after the final-OOS start are withheld (see
    ``research.periods.seal_cutoff``). Only the one-time final evaluation passes ``oos_access``.
    ``last_bar`` additionally withholds every row dated after it (store rows are skipped before
    their values are parsed); used by follow-up studies through ``StudyContext``."""
    from soxl_alert.config import load_config
    from soxl_alert.research.periods import seal_cutoff

    cfg = cfg if cfg is not None else load_config()
    before = seal_cutoff(cfg, oos_access)
    limit = None if last_bar is None else pd.Timestamp(last_bar) + pd.Timedelta(days=1)
    if before is None and _is_store(manifest_path, source_id):
        # unsealed (final evaluation, or after it): development rows from the frozen development
        # store, final-OOS rows from the separate OOS store; corrections in the OOS store to
        # earlier dates are never used.
        start = pd.Timestamp(str(cfg["research"]["final_oos_start"]))
        dev_before = start if limit is None else min(start, limit)
        dev = _load_source(manifest_path, source_id, root, dev_before, None, "dev")
        if limit is not None and limit <= start:
            return dev
        oos = _load_source(manifest_path, source_id, root, limit, start, "oos")
        return combine_dev_oos(dev, oos, start)
    if limit is not None:
        before = limit if before is None else min(before, limit)
    data = _load_source(manifest_path, source_id, root, before)
    if before is not None and len(data.frame) and data.frame.index.max() >= before:
        raise AssertionError(f"{source_id}: sealed rows leaked through the loader")
    return data


def _is_store(manifest_path, source_id) -> bool:
    entry = load_manifest(manifest_path).get(source_id, {})
    return entry.get("kind") == "soxl_alert_store"


def combine_dev_oos(dev: OhlcvData, oos: OhlcvData, start: pd.Timestamp) -> OhlcvData:
    """Join development rows (< start) and final-OOS rows (>= start). Refuses overlap, duplicate
    dates, or any NYSE session missing between the last development row and the first OOS row."""
    from soxl_alert.data import calendar as cal

    d, o = dev.frame, oos.frame
    if len(d) and d.index.max() >= start:
        raise DataSchemaError("development rows reach the final-OOS start")
    if len(o) and o.index.min() < start:
        raise DataSchemaError("final-OOS rows start before the final-OOS start")
    if d.index.has_duplicates or o.index.has_duplicates:
        raise DataSchemaError("duplicate dates in a store")
    if len(d) and len(o):
        gap = cal.sessions(
            (d.index.max() + pd.Timedelta(days=1)).date(),
            (o.index.min() - pd.Timedelta(days=1)).date(),
        )
        if len(gap):
            raise DataSchemaError(f"sessions missing at the dev/OOS boundary: {list(gap)[:5]}")
    frame = pd.concat([d, o]).sort_index(kind="stable")
    meta = replace(
        dev.meta,
        path=f"{dev.meta.path} (< {start.date()}) + {oos.meta.path} (>= {start.date()})",
        sha256=f"dev:{dev.meta.sha256} oos:{oos.meta.sha256}",
        origin=f"dev: {dev.meta.origin} | oos: {oos.meta.origin}",
        rows=len(frame),
        last_date=frame.index[-1].date().isoformat() if len(frame) else None,
        excluded_partial=tuple(dev.meta.excluded_partial) + tuple(oos.meta.excluded_partial),
    )
    return OhlcvData(frame=frame, meta=meta)


def _load_source(manifest_path, source_id, root, before, since=None, role="dev") -> OhlcvData:
    sources = load_manifest(manifest_path)
    if source_id not in sources:
        raise DataSchemaError(f"Source '{source_id}' not in manifest {manifest_path}")
    entry = sources[source_id]
    if entry.get("kind") == "soxl_alert_store":
        from soxl_alert.data import store

        if "symbol" in entry:
            return store.load_store_market(
                Path(root), entry["symbol"], source_id, before, since, role
            )
        return store.load_store_macro(Path(root), entry["macro"], source_id, before, since, role)
    refuse_live_path(entry.get("path", ""))
    columns = tuple(c for c in entry.get("columns", ["date", "close"]) if c != "adj_close")
    data = load_ohlcv(
        Path(root) / entry["path"], source_id=source_id, required=columns, manifest_entry=entry
    )
    data = OhlcvData(data.frame, replace(data.meta, path=entry["path"]))  # repo-relative
    if before is not None:  # single-file CSV sources: parsed, then the sealed rows are dropped
        kept = data.frame.loc[data.frame.index < before]
        last = kept.index[-1].date().isoformat() if len(kept) else None
        data = OhlcvData(kept, replace(data.meta, rows=len(kept), last_date=last))
    if data.meta.manifest_sha256_ok is False:
        raise DataSchemaError(
            f"{source_id}: sha256 {data.meta.sha256} does not match the manifest. The file changed;"
            " update data/manifest.yaml deliberately if the new file is intended."
        )
    return data


def today_utc() -> dt.date:
    return dt.datetime.now(dt.UTC).date()
