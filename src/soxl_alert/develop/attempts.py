"""Append-only, hash-chained attempt log ``experiments/S2/attempts.jsonl`` (decision record 22).

Two lines per attempt: ``declared`` (written and committed BEFORE the run: configuration, its
SHA-256, the reason, the code commit) and ``result`` (status, summary, result-file SHA-256). Each
line's ``prev`` is the SHA-256 of the previous line ("GENESIS" first); with git every committed
version must be a prefix of the current file, so a removed or edited line is detected.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from soxl_alert.study import gitutil
from soxl_alert.study.errors import StudyRefused

GENESIS = "GENESIS"
REL = "experiments/S2/attempts.jsonl"


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def sha(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def path(root: Path, rel: str = REL) -> Path:
    return Path(root) / rel


def lines(root: Path, rel: str = REL) -> list[str]:
    p = path(root, rel)
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def entries(root: Path, rel: str = REL) -> list[dict]:
    return [json.loads(x) for x in lines(root, rel)]


def append(root: Path, entry: dict, rel: str = REL) -> dict:
    ls = lines(root, rel)
    prev = hashlib.sha256(ls[-1].encode()).hexdigest() if ls else GENESIS
    full = {"utc": datetime.now(UTC).isoformat(timespec="seconds"), **entry, "prev": prev}
    with path(root, rel).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(full, sort_keys=True, ensure_ascii=False) + "\n")
    return full


def verify(root: Path, use_git: bool = True, rel: str = REL) -> int:
    prev = GENESIS
    ls = lines(root, rel)
    for i, line in enumerate(ls):
        if json.loads(line).get("prev") != prev:
            raise StudyRefused(f"attempt log broken at line {i + 1}")
        prev = hashlib.sha256(line.encode()).hexdigest()
    if use_git:
        current = path(root, rel).read_text(encoding="utf-8") if path(root, rel).exists() else ""
        for commit in gitutil.history(root, rel):
            old = gitutil.show(root, commit, rel) or ""
            if not current.startswith(old):
                raise StudyRefused(f"attempt log rewritten after commit {commit[:8]}")
    return len(ls)


def status(root: Path) -> dict[int, dict]:
    """{n: {"declared": entry, "result": entry or None}} in attempt order."""
    out: dict[int, dict] = {}
    for e in entries(root):
        n = int(e["n"])
        if e["phase"] == "declared":
            if n in out:
                raise StudyRefused(f"attempt {n} declared twice")
            if out and n != max(out) + 1:
                raise StudyRefused(f"attempt {n} declared out of order")
            if out and out[max(out)]["result"] is None:
                raise StudyRefused(f"attempt {n} declared before attempt {max(out)} has a result")
            out[n] = {"declared": e, "result": None}
        elif e["phase"] == "result":
            if n not in out or out[n]["result"] is not None:
                raise StudyRefused(f"result for attempt {n} without a single open declaration")
            out[n]["result"] = e
        else:
            raise StudyRefused(f"unknown phase {e['phase']!r}")
    return out
