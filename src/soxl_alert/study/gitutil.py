"""Small git helpers shared by the firewall (read-only queries)."""

from __future__ import annotations

import subprocess
from pathlib import Path


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def committed_and_clean(root: Path, rel: str) -> bool:
    """True when ``rel`` is tracked and identical to HEAD (no uncommitted change)."""
    tracked = git(root, "ls-files", "--error-unmatch", rel).returncode == 0
    clean = git(root, "diff", "--quiet", "HEAD", "--", rel).returncode == 0
    return tracked and clean


def history(root: Path, rel: str) -> list[str]:
    r = git(root, "log", "--all", "--format=%H", "--", rel)
    return [h for h in r.stdout.split() if h] if r.returncode == 0 else []


def show(root: Path, commit: str, rel: str) -> str | None:
    r = git(root, "show", f"{commit}:{rel}")
    return r.stdout if r.returncode == 0 else None


def first_commit_time(root: Path, rel: str) -> str | None:
    r = git(root, "log", "--diff-filter=A", "--format=%cI", "--", rel)
    lines = [x for x in r.stdout.split() if x]
    return lines[-1] if lines else None


def tree_clean(root: Path) -> bool:
    r = git(root, "status", "--porcelain")
    return r.returncode == 0 and r.stdout.strip() == ""
