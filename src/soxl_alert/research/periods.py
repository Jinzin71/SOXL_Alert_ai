"""Development vs final out-of-sample (OOS) periods, and the guard that keeps OOS sealed.

The plan (section 7) requires an untouched final OOS segment used once, for the final evaluation
only. Label thresholds, features, hyperparameters, calibration and model choice must never see it.
So the boundary is fixed in config *before* any label statistic is computed, and everything that
reads labels goes through ``development_rows``, which also purges rows whose label window would
reach into the OOS period.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import numpy as np
import pandas as pd

FINAL_EVALUATION_TOKEN = "I-AM-RUNNING-THE-ONE-FINAL-EVALUATION"


class SealedPeriodError(PermissionError):
    """Raised when code tries to read final-OOS rows outside the final evaluation."""


@dataclass(frozen=True)
class ResearchPeriods:
    final_oos_start: dt.date
    embargo_sessions: int
    warmup_sessions: int

    @classmethod
    def from_config(cls, cfg: dict) -> ResearchPeriods:
        r = cfg["research"]
        return cls(
            final_oos_start=dt.date.fromisoformat(str(r["final_oos_start"])),
            embargo_sessions=int(r["embargo_sessions"]),
            warmup_sessions=int(cfg["indicators"]["warmup_sessions"]),
        )


def development_mask(index: pd.DatetimeIndex, label_end: pd.Series | None, p: ResearchPeriods):
    """True for rows usable in development: after warm-up, before the OOS start, and (when label
    end dates are given) with the whole label window plus the embargo ending before the OOS start.
    """
    oos = pd.Timestamp(p.final_oos_start)
    pos = np.arange(len(index))
    boundary = int(np.searchsorted(index.values, oos.to_datetime64()))
    mask = (pos >= p.warmup_sessions) & (pos < boundary)
    if label_end is not None:
        end_pos = index.get_indexer(pd.DatetimeIndex(label_end.reindex(index)))
        mask &= (end_pos >= 0) & (end_pos + p.embargo_sessions < boundary)
    return pd.Series(mask, index=index)


def development_rows(frame: pd.DataFrame, label_end: pd.Series | None, p: ResearchPeriods):
    return frame.loc[development_mask(frame.index, label_end, p)]


def seal_cutoff(cfg: dict, oos_access: str | None = None) -> pd.Timestamp | None:
    """The date from which raw rows are withheld when data are loaded.

    Default (no ``oos_access``) and while ``research.oos_evaluated`` is false: the final-OOS start,
    so loaders return development-period rows only and the sealed rows never reach a caller.
    Only the one-time final evaluation passes the token and gets every row. After that
    evaluation is recorded (``oos_evaluated: true``) the period is no longer held out.
    """
    if oos_access is not None:
        if oos_access != FINAL_EVALUATION_TOKEN:
            raise SealedPeriodError("wrong token: the final OOS period stays sealed")
        return None
    if cfg["research"].get("oos_evaluated"):
        return None
    return pd.Timestamp(str(cfg["research"]["final_oos_start"]))


def final_oos_rows(frame: pd.DataFrame, p: ResearchPeriods, token: str) -> pd.DataFrame:
    """The sealed OOS rows. Only the single final evaluation (Phase 5/7) may pass the token."""
    if token != FINAL_EVALUATION_TOKEN:
        raise SealedPeriodError(
            f"Final OOS period (from {p.final_oos_start}) is sealed. It may be read once, by the "
            "final evaluation, after model selection is frozen."
        )
    return frame.loc[frame.index >= pd.Timestamp(p.final_oos_start)]
