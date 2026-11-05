"""Checks that the T7 records are untouched (G4/G7), single-commit results (G7) and the overlap
between the old OOS and the new evaluation window (proposal 4.5)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

from soxl_alert.study import gitutil
from soxl_alert.study.config import StudyConfig
from soxl_alert.study.errors import StudyRefused


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def t7_problems(root: Path, cfg: StudyConfig) -> list[str]:
    ref = cfg.t7_reference
    out = []
    for rel, digest in ref["files"].items():
        p = Path(root) / rel
        if not p.exists() or sha256(p) != digest:
            out.append(f"changed: {rel}")
    res = Path(root) / ref["result_path"]
    if res.exists():
        r = json.loads(res.read_text(encoding="utf-8"))
        for k, v in ref["result_fields"].items():
            if r.get(k) != v:
                out.append(f"result field {k} is {r.get(k)!r}, expected {v!r}")
    return out


def require_t7_intact(root: Path, cfg: StudyConfig) -> None:
    problems = t7_problems(root, cfg)
    if problems:
        raise StudyRefused(f"T7 records changed: {problems}")


def single_commit_unchanged(root: Path, rel: str) -> bool:
    commits = gitutil.history(root, rel)
    if len(commits) != 1:
        return False
    old = gitutil.show(root, commits[0], rel)
    return old is not None and (Path(root) / rel).read_text(encoding="utf-8") == old


def overlap_check(cfg: StudyConfig, first_eval_row: dt.date, dev_outcome_max: dt.date) -> None:
    """Refuse an evaluation window that could share a row or an outcome bar with the old OOS or
    with the development rows."""
    if first_eval_row < cfg.new_data_first_bar:
        raise StudyRefused("evaluation would start before the new-data start")
    if first_eval_row <= cfg.old_oos_last_outcome_bar:
        raise StudyRefused("evaluation rows overlap the old OOS outcome bars")
    if dev_outcome_max >= first_eval_row:
        raise StudyRefused("development outcome bars reach the evaluation window")
