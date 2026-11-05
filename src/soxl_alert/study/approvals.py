"""Committed approval records ``experiments/<ID>/approvals.json`` (one entry per user decision).

An entry: {"item": "F", "decision": "approved", "decided": "2026-11-06", "record": "<report>",
"scope": "...", "step"/"checkpoint": optional}. Firewall functions call ``require`` before acting;
with git the file must be committed and unmodified, so an approval cannot be typed in on the fly.
"""

from __future__ import annotations

import json
from pathlib import Path

from soxl_alert.study import gitutil
from soxl_alert.study.config import study_dir
from soxl_alert.study.errors import StudyRefused


def approvals_path(root: Path, study_id: str) -> Path:
    return study_dir(root, study_id) / "approvals.json"


def entries(root: Path, study_id: str) -> list[dict]:
    path = approvals_path(root, study_id)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("approvals", [])


def require(root: Path, study_id: str, item: str, use_git: bool = True, **match) -> dict:
    path = approvals_path(root, study_id)
    if (
        use_git
        and path.exists()
        and not gitutil.committed_and_clean(root, str(path.relative_to(root)))
    ):
        raise StudyRefused(f"{path} has uncommitted changes; approvals must be committed")
    for e in entries(root, study_id):
        if (
            e.get("item") == item
            and e.get("decision") == "approved"
            and all(e.get(k) == v for k, v in match.items())
        ):
            return e
    extra = f" {match}" if match else ""
    raise StudyRefused(f"study {study_id}: approval item {item}{extra} has not been granted")
