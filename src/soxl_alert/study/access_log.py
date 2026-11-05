"""Append-only, hash-chained access log ``experiments/<ID>/access_log.jsonl`` (firewall G5).

Each line is a JSON object whose ``prev`` is the SHA-256 of the previous line's text ("GENESIS"
for the first). ``verify`` rejects an edited or reordered line, and with git also a line that was
removed after being committed (every committed version must be a prefix of the current file).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from soxl_alert.study import gitutil
from soxl_alert.study.config import study_dir
from soxl_alert.study.errors import StudyRefused

GENESIS = "GENESIS"


def log_path(root: Path, study_id: str) -> Path:
    return study_dir(root, study_id) / "access_log.jsonl"


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def append(root: Path, study_id: str, action: str, **details) -> dict:
    path = log_path(root, study_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = _lines(path)
    prev = hashlib.sha256(lines[-1].encode()).hexdigest() if lines else GENESIS
    entry = {
        "utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "study_id": study_id,
        "action": action,
        "details": details,
        "prev": prev,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
    return entry


def verify(root: Path, study_id: str, use_git: bool = True) -> int:
    """Number of verified lines; raises StudyRefused on any break."""
    path = log_path(root, study_id)
    lines = _lines(path)
    prev = GENESIS
    for i, line in enumerate(lines):
        entry = json.loads(line)
        if entry.get("prev") != prev or entry.get("study_id") != study_id:
            raise StudyRefused(f"access log broken at line {i + 1}")
        prev = hashlib.sha256(line.encode()).hexdigest()
    if use_git:
        rel = str(path.relative_to(root))
        current = path.read_text(encoding="utf-8") if path.exists() else ""
        for commit in gitutil.history(root, rel):
            old = gitutil.show(root, commit, rel)
            if old is not None and not current.startswith(old):
                raise StudyRefused(f"access log lost committed lines (commit {commit[:12]})")
    return len(lines)
