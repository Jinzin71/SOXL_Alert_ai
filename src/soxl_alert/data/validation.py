"""Data-quality checks for daily OHLCV series. Checks report; they never modify the data.

Severity:
- ERROR: the series must not be used as is (duplicates, non-sessions, broken OHLC, bad values).
- WARNING: usable but a property every downstream user must know (gaps, flat bars, suspect jumps).
- INFO: facts recorded for provenance (adjustment convention, order in file, coverage).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from soxl_alert.data import calendar
from soxl_alert.data.loader import OhlcvData

ERROR, WARNING, INFO = "ERROR", "WARNING", "INFO"


@dataclass(frozen=True)
class Issue:
    severity: str
    code: str
    message: str
    count: int = 0
    examples: list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    source_id: str
    rows: int
    first_date: str | None
    last_date: str | None
    issues: list[Issue] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not any(i.severity == ERROR for i in self.issues)

    def codes(self, severity: str | None = None) -> set[str]:
        return {i.code for i in self.issues if severity is None or i.severity == severity}

    def to_dict(self) -> dict:
        out = asdict(self)
        out["ok"] = self.ok
        return out


def _dates(index: pd.Index, limit: int = 10) -> list[str]:
    return [pd.Timestamp(d).date().isoformat() for d in list(index)[:limit]]


@dataclass(frozen=True)
class Thresholds:
    ohlc_relative_tolerance: float = 1e-6
    split_suspect_return_low: float = -0.45
    split_suspect_return_high: float = 0.80

    @classmethod
    def from_config(cls, cfg: dict | None) -> Thresholds:
        cfg = cfg or {}
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: float(v) for k, v in cfg.items() if k in keys})


def validate_ohlcv(
    data: OhlcvData,
    *,
    as_of: dt.date | None = None,
    thresholds: Thresholds | None = None,
) -> ValidationReport:
    t = thresholds or Thresholds()
    df = data.frame
    meta = data.meta
    rep = ValidationReport(meta.source_id, len(df), meta.first_date, meta.last_date)
    add = rep.issues.append

    # Provenance facts.
    add(
        Issue(
            INFO,
            "provenance",
            f"origin={meta.origin}; retrieved={meta.retrieved}; "
            f"timezone={meta.timezone}; date format={meta.date_format}; sha256={meta.sha256[:12]}…",
        )
    )
    add(Issue(INFO, "adjustment_convention", f"declared: {meta.adjustment}"))
    if meta.manifest_sha256_ok is False:
        add(Issue(ERROR, "sha256_mismatch", "file does not match the manifest checksum"))

    # Ordering and duplicates.
    if meta.file_order == "unordered":
        add(
            Issue(
                WARNING, "file_unordered", "rows in the file are not in date order (sorted on load)"
            )
        )
    else:
        add(
            Issue(
                INFO, "file_order", f"rows in file are {meta.file_order}; sorted ascending on load"
            )
        )
    dup = df.index[df.index.duplicated(keep=False)]
    if len(dup):
        add(
            Issue(
                ERROR,
                "duplicate_dates",
                "same date appears more than once",
                int(dup.nunique()),
                _dates(dup.unique()),
            )
        )

    # Calendar: rows on non-sessions, sessions with no row.
    idx = df.index.unique()
    non_sessions = [d for d in idx if not calendar.is_session(d.date())]
    if non_sessions:
        add(
            Issue(
                ERROR,
                "non_session_dates",
                "rows dated on days the NYSE was closed",
                len(non_sessions),
                [f"{d.date()} ({calendar.closure_reason(d.date())})" for d in non_sessions[:10]],
            )
        )
    if len(idx):
        expected = calendar.sessions(idx[0].date(), idx[-1].date())
        missing = expected.difference(idx)
        if len(missing):
            add(
                Issue(
                    WARNING,
                    "missing_sessions",
                    "NYSE sessions with no row inside the covered range",
                    len(missing),
                    _dates(missing),
                )
            )
        rep.stats["expected_sessions"] = len(expected)

    # Values.
    price_cols = [c for c in ("open", "high", "low", "close", "adj_close") if c in df]
    nan_mask = df[price_cols + (["volume"] if "volume" in df else [])].isna()
    if nan_mask.any().any():
        rows = df.index[nan_mask.any(axis=1)]
        add(Issue(ERROR, "missing_values", "empty price/volume cells", len(rows), _dates(rows)))
    nonpos = (df[price_cols] <= 0).any(axis=1)
    if nonpos.any():
        add(
            Issue(
                ERROR,
                "non_positive_price",
                "price <= 0",
                int(nonpos.sum()),
                _dates(df.index[nonpos]),
            )
        )
    finite = (
        np.isfinite(df[price_cols].to_numpy(dtype=float)).all(axis=1)
        | nan_mask[price_cols].any(axis=1).to_numpy()
    )
    if not finite.all():
        add(Issue(ERROR, "non_finite_price", "inf price", int((~finite).sum())))
    if "volume" in df:
        neg = df["volume"] < 0
        if neg.any():
            add(
                Issue(ERROR, "negative_volume", "volume < 0", int(neg.sum()), _dates(df.index[neg]))
            )
        zero = df["volume"] == 0
        if zero.any():
            add(
                Issue(
                    WARNING,
                    "zero_volume",
                    "volume == 0 (volume features unusable on these rows)",
                    int(zero.sum()),
                    _dates(df.index[zero]),
                )
            )

    # OHLC consistency, with a relative tolerance for float32-rounded vendor prices.
    if {"open", "high", "low", "close"} <= set(df.columns):
        tol = t.ohlc_relative_tolerance
        hi_needed = df[["open", "close", "low"]].max(axis=1)
        lo_needed = df[["open", "close"]].min(axis=1)
        bad_hi = df["high"] < hi_needed * (1 - tol)
        bad_lo = df["low"] > lo_needed * (1 + tol)
        bad = bad_hi | bad_lo
        if bad.any():
            add(
                Issue(
                    ERROR,
                    "ohlc_inconsistent",
                    "High < max(Open,Close,Low) or Low > min(Open,Close)",
                    int(bad.sum()),
                    _dates(df.index[bad]),
                )
            )
        flat = (df["open"] == df["high"]) & (df["high"] == df["low"]) & (df["low"] == df["close"])
        if flat.any():
            add(
                Issue(
                    WARNING,
                    "flat_bars",
                    "Open=High=Low=Close (close-only bar; range features invalid)",
                    int(flat.sum()),
                    _dates(df.index[flat]),
                )
            )
        rep.stats["flat_bars"] = int(flat.sum())

    # Suspect jumps (an unadjusted split shows up as a single huge close-to-close move).
    if "close" in df and len(df) > 1:
        ret = df["close"].pct_change()
        jumps = (ret < t.split_suspect_return_low) | (ret > t.split_suspect_return_high)
        if jumps.any():
            add(
                Issue(
                    WARNING,
                    "suspect_jump",
                    "close-to-close move beyond split-suspect bounds "
                    f"[{t.split_suspect_return_low:+.0%}, {t.split_suspect_return_high:+.0%}]",
                    int(jumps.sum()),
                    _dates(df.index[jumps]),
                )
            )
        rep.stats["daily_return_min"] = float(ret.min())
        rep.stats["daily_return_min_date"] = ret.idxmin().date().isoformat()
        rep.stats["daily_return_max"] = float(ret.max())
        rep.stats["daily_return_max_date"] = ret.idxmax().date().isoformat()

    # Adjusted vs unadjusted columns.
    if "adj_close" in df and "close" in df:
        ratio = df["adj_close"] / df["close"]
        same = np.isclose(ratio, 1.0, rtol=1e-9, atol=0)
        rep.stats["adj_close_equals_close_share"] = float(same.mean())
        if same.all():
            add(
                Issue(
                    INFO,
                    "adj_close_equals_close",
                    "Adj Close equals Close on every row: the Close column is itself adjusted "
                    "(or the series had no distributions). OHLC are then on the adjusted basis.",
                )
            )
        else:
            add(
                Issue(
                    INFO,
                    "adj_close_differs",
                    f"Adj Close/Close ratio ranges {ratio.min():.6f}..{ratio.max():.6f}: Close is "
                    "as-traded, Adj Close carries the distribution adjustment.",
                )
            )

    # Incomplete bars the loader dropped (e.g. an intraday run that stored only the open).
    if meta.excluded_partial:
        add(
            Issue(
                WARNING,
                "partial_bars_excluded",
                "incomplete bars (missing high/low/close/volume) excluded on load",
                len(meta.excluded_partial),
                list(meta.excluded_partial[:10]),
            )
        )

    # Point-in-time: a bar must not be marked available before its session could have closed.
    # The earliest NYSE close is 13:00 ET (half days), so anything earlier is a look-ahead leak.
    if "available_at" in df:
        earliest_close = (
            pd.DatetimeIndex(df.index)
            .tz_localize("America/New_York")
            .__add__(pd.Timedelta(hours=13))
            .tz_convert("UTC")
        )
        early = df["available_at"].to_numpy() < earliest_close.to_numpy()
        if early.any():
            add(
                Issue(
                    ERROR,
                    "available_before_close",
                    "available_at is earlier than the session's earliest possible close (13:00 ET)",
                    int(early.sum()),
                    _dates(df.index[early]),
                )
            )
        lag = (df["available_at"] - earliest_close).dt.total_seconds() / 3600
        rep.stats["available_at_hours_after_13et_median"] = float(lag.median())

    # Staleness relative to the expected latest settled session.
    if as_of is not None and len(idx):
        expected_last = calendar.last_session_on_or_before(as_of - dt.timedelta(days=1))
        last = idx[-1].date()
        lag = (
            len(calendar.sessions(last + dt.timedelta(days=1), expected_last))
            if last < expected_last
            else 0
        )
        rep.stats["sessions_behind_as_of"] = lag
        if lag > 0:
            add(
                Issue(
                    WARNING,
                    "stale",
                    f"last row {last} is {lag} session(s) behind {expected_last} "
                    f"(as of {as_of}); refresh before any live use",
                    lag,
                )
            )
    return rep


@dataclass(frozen=True)
class CrossCheck:
    primary: str
    other: str
    overlap: int
    only_in_primary: int
    only_in_other: int
    median_ratio: float
    max_abs_rel_diff: float
    rows_over_tolerance: int
    tolerance: float
    ratio_by_year: dict[str, float]
    examples_over_tolerance: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def cross_check_close(
    primary: OhlcvData,
    other: OhlcvData,
    tolerance: float = 0.005,
    primary_column: str = "close",
) -> CrossCheck:
    """Compare closes on overlapping dates. ratio = other / primary."""
    a = primary.frame[primary_column]
    b = other.frame["close"]
    common = a.index.intersection(b.index)
    ratio = (b.loc[common] / a.loc[common]).astype(float)
    rel = (ratio - 1.0).abs()
    over = rel > tolerance
    by_year = ratio.groupby(ratio.index.year).median()
    return CrossCheck(
        primary=f"{primary.meta.source_id}.{primary_column}",
        other=other.meta.source_id,
        overlap=len(common),
        only_in_primary=len(a.index.difference(b.index)),
        only_in_other=len(b.index.difference(a.index)),
        median_ratio=float(ratio.median()) if len(ratio) else float("nan"),
        max_abs_rel_diff=float(rel.max()) if len(rel) else float("nan"),
        rows_over_tolerance=int(over.sum()),
        tolerance=tolerance,
        ratio_by_year={str(k): round(float(v), 6) for k, v in by_year.items()},
        examples_over_tolerance=[
            f"{d.date()} ratio={ratio[d]:.4f}"
            for d in rel[over].sort_values(ascending=False).index[:5]
        ],
    )
