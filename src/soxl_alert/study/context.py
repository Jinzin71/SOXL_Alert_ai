"""``StudyContext``: the only entry point through which a follow-up study reads development data
(firewall G1). The old final-OOS period may be used for development only after the committed
D1-B unblock (approval B); rows from the new-data start on are never returned here."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from soxl_alert.data import calendar as cal
from soxl_alert.study import access_log, approvals
from soxl_alert.study.config import load_study
from soxl_alert.study.errors import EvaluationDataSealed, StudyRefused


class StudyContext:
    def __init__(self, root: Path, study_id: str, use_git: bool = True):
        self.root = Path(root)
        self.study_id = study_id
        self.use_git = use_git
        self.cfg = load_study(self.root, study_id)

    def development_outcome_max(self) -> dt.date:
        """Latest label-outcome bar a development row may use."""
        unblock = self.cfg.unblock
        if unblock is None:  # option A: label outcome bars before the old OOS start
            return cal.last_session_on_or_before(self.cfg.old_oos_first_row - dt.timedelta(days=1))
        approvals.require(self.root, self.study_id, "B", self.use_git)
        log = access_log.log_path(self.root, self.study_id)
        lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        if not any(json.loads(x)["action"] == "development_unblock_recorded" for x in lines):
            raise StudyRefused("the D1-B unblock is not recorded in the access log")
        return dt.date.fromisoformat(str(unblock["label_outcome_max"]))

    def refuse_new_rows(self, index: pd.DatetimeIndex) -> None:
        if len(index) and index.max() >= pd.Timestamp(self.cfg.new_data_first_bar):
            raise EvaluationDataSealed(
                f"rows on or after {self.cfg.new_data_first_bar} are evaluation-side and never "
                "enter a study's development data"
            )

    def development_rows(self, frame: pd.DataFrame, label_end: pd.Series) -> pd.DataFrame:
        """Rows whose whole label window ends on or before the allowed outcome bar."""
        self.refuse_new_rows(frame.index)
        top = pd.Timestamp(self.development_outcome_max())
        ends = pd.to_datetime(label_end.reindex(frame.index))
        keep = ends.notna() & (ends <= top)
        return frame.loc[keep.to_numpy()]

    def load_development(self, source_id: str, cfg: dict | None = None):
        """Development data of one manifest source. Needs approval F (development start)."""
        approvals.require(self.root, self.study_id, "F", self.use_git)
        from soxl_alert.data.loader import load_source

        data = load_source(self.root / "data" / "manifest.yaml", source_id, self.root, cfg=cfg)
        self.refuse_new_rows(data.frame.index)
        access_log.append(self.root, self.study_id, "development_load", source=source_id)
        return data

    def development_dataset(self, cfg: dict, last_bar: dt.date):
        """The feature/label dataset of the study's development data, read only to ``last_bar``
        (rows after it are skipped before their values are parsed). Needs approval F; the bar may
        not pass the allowed outcome bar; every call is logged (G5)."""
        approvals.require(self.root, self.study_id, "F", self.use_git)
        top = self.development_outcome_max()
        if last_bar > top:
            raise StudyRefused(f"development data end at {top}; {last_bar} is past it")
        from soxl_alert.features.dataset import build_dataset

        ds = build_dataset(cfg, self.root, last_bar=last_bar)
        self.refuse_new_rows(ds.features.index)
        if len(ds.features.index) and ds.features.index.max() > pd.Timestamp(last_bar):
            raise AssertionError("rows after last_bar reached the dataset")
        access_log.append(
            self.root,
            self.study_id,
            "development_dataset",
            last_bar=last_bar.isoformat(),
            first=str(ds.features.index.min().date()),
            last=str(ds.features.index.max().date()),
            sources={k: v.get("sha256") for k, v in ds.sources.items()},
        )
        return ds
