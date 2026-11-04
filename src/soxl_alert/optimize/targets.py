"""Phase 5 targets: development rows of one label, including the non-directional ``any``.

``any`` = the up or the down barrier was touched within h sessions (a same-day touch of both,
``ambiguous``, counts). Only development rows (``Dataset.dev_mask``) with a known label are kept.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from soxl_alert.features.dataset import Dataset


@dataclass(frozen=True)
class Target:
    tid: str
    scenario: str
    horizon: int
    direction: str  # up | down | any

    @property
    def key(self) -> str:
        return f"{self.scenario}__h{self.horizon}__{self.direction}"


@dataclass
class TargetRows:
    target: Target
    index: pd.DatetimeIndex
    y: np.ndarray
    t1: pd.Series
    cls: pd.Series | None  # up/down/ambiguous/normal for barrier labels
    lead: pd.Series  # sessions to the first touch (h when not available)


def targets_from_config(cfg: dict) -> dict[str, Target]:
    return {t: Target(t, s, int(h), d) for t, (s, h, d) in cfg["phase5"]["targets"].items()}


def target_rows(ds: Dataset, target: Target) -> TargetRows:
    lab = ds.labels
    base = f"{target.scenario}__h{target.horizon}"
    up, down = lab[f"{base}__up"], lab[f"{base}__down"]
    if target.direction == "up":
        y_all = up
    elif target.direction == "down":
        y_all = down
    elif target.direction == "any":
        y_all = pd.concat([up, down], axis=1).max(axis=1, skipna=False)
    else:
        raise ValueError(f"unknown direction {target.direction}")
    rows = ds.dev_mask & y_all.notna()
    idx = ds.features.index[rows.to_numpy()]
    cls = lab.get(f"{base}__cls")
    fu, fd = lab.get(f"{base}__first_up"), lab.get(f"{base}__first_down")
    if fu is None:
        lead = pd.Series(float(target.horizon), index=idx)
    elif target.direction == "up":
        lead = fu.loc[idx]
    elif target.direction == "down":
        lead = fd.loc[idx]
    else:
        lead = pd.concat([fu.loc[idx], fd.loc[idx]], axis=1).min(axis=1)
    if idx.max() >= pd.Timestamp(ds.periods.final_oos_start):
        raise AssertionError("target rows reach the final OOS period")
    return TargetRows(
        target,
        idx,
        y_all.loc[idx].astype(int).to_numpy(),
        lab[f"{base}__t1"].loc[idx],
        cls.loc[idx] if cls is not None else None,
        lead,
    )
