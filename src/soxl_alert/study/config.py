"""Study configuration (``config/studies/<ID>.yaml``) and the study's record paths."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import yaml

from soxl_alert.study.errors import StudyRefused


@dataclass(frozen=True)
class StudyConfig:
    study_id: str
    raw: dict

    @property
    def old_oos_first_row(self) -> dt.date:
        return dt.date.fromisoformat(str(self.raw["periods"]["old_oos_first_row"]))

    @property
    def old_oos_last_outcome_bar(self) -> dt.date:
        return dt.date.fromisoformat(str(self.raw["periods"]["old_oos_last_outcome_bar"]))

    @property
    def new_data_first_bar(self) -> dt.date:
        return dt.date.fromisoformat(str(self.raw["periods"]["new_data_first_bar"]))

    @property
    def embargo_sessions(self) -> int:
        return int(self.raw["periods"]["evaluation"]["embargo_sessions"])

    @property
    def unblock(self) -> dict | None:
        return self.raw["periods"]["development"].get("approved_unblock")

    @property
    def registered_files(self) -> list[str]:
        return list(self.raw.get("registered_files", []))

    @property
    def t7_reference(self) -> dict:
        return self.raw["t7_reference"]


def study_dir(root: Path, study_id: str) -> Path:
    return Path(root) / "experiments" / study_id


def config_path(root: Path, study_id: str) -> Path:
    return Path(root) / "config" / "studies" / f"{study_id}.yaml"


def load_study(root: Path, study_id: str) -> StudyConfig:
    path = config_path(root, study_id)
    if not path.exists():
        raise StudyRefused(f"no study configuration {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw.get("study_id") != study_id:
        raise StudyRefused(f"{path}: study_id does not match")
    cfg = StudyConfig(study_id, raw)
    if cfg.new_data_first_bar <= cfg.old_oos_last_outcome_bar:
        raise StudyRefused("new data must start after the last outcome bar of the old OOS")
    unblock = cfg.unblock
    if unblock is not None:
        if unblock.get("decision") != "D1-B":
            raise StudyRefused("the only allowed development unblock is decision D1-B")
        top = dt.date.fromisoformat(str(unblock["label_outcome_max"]))
        if top > cfg.old_oos_last_outcome_bar or top >= cfg.new_data_first_bar:
            raise StudyRefused("the D1-B unblock may not reach past the old OOS outcome bars")
    return cfg
