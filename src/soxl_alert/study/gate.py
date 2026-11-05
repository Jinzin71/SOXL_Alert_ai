"""Sealed sample counter (firewall G6): answers only "enough events / not yet" at a registered
checkpoint, once per checkpoint, after approval I for that checkpoint. Never returns the count,
dates, prices or scores, and never loads a model."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from soxl_alert.study import access, access_log, approvals, gitutil
from soxl_alert.study.config import study_dir
from soxl_alert.study.errors import StudyRefused


def schedule(rule: dict) -> list[int]:
    return list(range(int(rule["min_rows"]), int(rule["max_rows"]) + 1, int(rule["step"])))


def sample_gate(
    root: Path,
    study_id: str,
    checkpoint_rows: int,
    count_events: Callable[[int], int],
    use_git: bool = True,
) -> bool:
    root = Path(root)
    reg_path = study_dir(root, study_id) / "registration.json"
    if not reg_path.exists():
        raise StudyRefused("no registration: the sample gate exists only after registration")
    if use_git and not gitutil.committed_and_clean(root, str(reg_path.relative_to(root))):
        raise StudyRefused("the registration must be committed")
    rule = json.loads(reg_path.read_text(encoding="utf-8")).get("sample_rule")
    if not rule:
        raise StudyRefused("the registration has no sample rule")
    if checkpoint_rows not in schedule(rule):
        raise StudyRefused(f"{checkpoint_rows} rows is not a registered checkpoint")
    approvals.require(root, study_id, "I", use_git, checkpoint=checkpoint_rows)
    log = access_log.log_path(root, study_id)
    done = log.exists() and any(
        json.loads(line)["action"] == "sample_gate"
        and json.loads(line)["details"].get("checkpoint") == checkpoint_rows
        for line in log.read_text(encoding="utf-8").splitlines()
    )
    if done:
        raise StudyRefused(f"the sample gate was already called at checkpoint {checkpoint_rows}")
    with access.granted("gate", study_id):
        enough = int(count_events(checkpoint_rows)) >= int(rule["min_events"])
    access_log.append(root, study_id, "sample_gate", checkpoint=checkpoint_rows, enough=enough)
    return enough
