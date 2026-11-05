"""One-time evaluator of a follow-up study (firewall G3, G4, G7, G8), generalising the T7 guards
to any study id without using the T7 evaluation token.

Order: registration (approval G, no phrase) -> approval phrase (approval J, step "issue"; only its
SHA-256 is stored) -> evaluation (approval J, step "run"): preflight (history, clean tree, hashes,
T7 records, access log, phrase, C-rule window, overlap) -> committed lock -> evaluation-store access
granted to ``run`` only -> result. A lock or result anywhere in git history ends the study id.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import secrets
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from soxl_alert.study import access, access_log, approvals, gitutil, integrity
from soxl_alert.study.config import config_path, load_study, study_dir
from soxl_alert.study.context import StudyContext
from soxl_alert.study.dates import evaluation_window
from soxl_alert.study.errors import StudyRefused

PKG = Path(__file__).resolve().parents[1]
FIXED_RESULT_FIELDS = {
    "operational_approval": "NOT_GRANTED",
    "model_type": "DIRECTIONLESS_LARGE_MOVE_ALERT",
    "evidence_scope": "SINGLE_HISTORICAL_MARKET_PATH",
    "t7_comparison_note": (
        "Comparison with T7 does not change T7's verdict (FAIL / HOLD / NOT_GRANTED)."
    ),
    "disclaimer": "Passing is NOT approval for live operation.",
}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _paths(root: Path, study_id: str) -> dict[str, Path]:
    d = study_dir(root, study_id)
    return {"reg": d / "registration.json", "lock": d / "LOCK", "result": d / "result.json"}


def code_hashes() -> dict[str, str]:
    return {
        str(p.relative_to(PKG.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(PKG.rglob("*.py"))
    }


def environment() -> dict:
    return {"python": sys.version.split()[0], "platform": platform.platform()}


def material(root: Path, study_id: str) -> dict:
    cfg = load_study(root, study_id)
    files = sorted({*cfg.registered_files, str(config_path(root, study_id).relative_to(root))})
    out = {}
    for rel in files:
        p = Path(root) / rel
        if not p.exists():
            raise StudyRefused(f"registered file missing: {rel}")
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return {"code": code_hashes(), "files": out, "environment": environment()}


def ended(root: Path, study_id: str, use_git: bool) -> str | None:
    p = _paths(root, study_id)
    if p["lock"].exists() or p["result"].exists():
        return "a lock or result file exists"
    if use_git:
        for key in ("lock", "result"):
            if gitutil.history(root, str(p[key].relative_to(root))):
                return "the git history contains a lock or result for this study"
    return None


def register(root: Path, study_id: str, use_git: bool = True) -> Path:
    root = Path(root)
    approvals.require(root, study_id, "G", use_git)
    why = ended(root, study_id, use_git)
    if why:
        raise StudyRefused(f"registration refused: {why}")
    cfg = load_study(root, study_id)
    integrity.require_t7_intact(root, cfg)
    p = _paths(root, study_id)
    if p["reg"].exists():
        raise StudyRefused("a registration exists; any change needs a new study id")
    if not cfg.raw.get("sample_rule"):
        raise StudyRefused("the study configuration has no sample rule")
    body = {
        "study_id": study_id,
        "registered_utc": _now(),
        "material": material(root, study_id),
        "sample_rule": cfg.raw["sample_rule"],
        "status": "active",
    }
    body["registration_id"] = (
        f"{study_id}-REG-"
        + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
    )
    body["approval"] = {"issued": False, "phrase_sha256": None, "issued_utc": None}
    p["reg"].parent.mkdir(parents=True, exist_ok=True)
    p["reg"].write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    access_log.append(root, study_id, "registered", registration_id=body["registration_id"])
    return p["reg"]


def issue_approval(root: Path, study_id: str, use_git: bool = True) -> str:
    root = Path(root)
    approvals.require(root, study_id, "J", use_git, step="issue")
    if ended(root, study_id, use_git):
        raise StudyRefused("the evaluation of this study has already been run")
    p = _paths(root, study_id)
    if not p["reg"].exists():
        raise StudyRefused("no registration")
    if use_git and not gitutil.committed_and_clean(root, str(p["reg"].relative_to(root))):
        raise StudyRefused("the registration must be committed before a phrase is issued")
    reg = json.loads(p["reg"].read_text(encoding="utf-8"))
    if reg["approval"]["issued"]:
        raise StudyRefused("an approval phrase was already issued for this registration")
    phrase = f"APPROVED-{study_id}-{reg['registration_id'][-8:]}-{secrets.token_hex(8)}"
    reg["approval"] = {
        "issued": True,
        "issued_utc": _now(),
        "phrase_sha256": hashlib.sha256(phrase.encode()).hexdigest(),
    }
    p["reg"].write_text(json.dumps(reg, indent=1) + "\n", encoding="utf-8")
    access_log.append(
        root, study_id, "approval_phrase_issued", registration_id=reg["registration_id"]
    )
    return phrase


def preflight(root: Path, study_id: str, phrase: str, use_git: bool = True) -> tuple[dict, dict]:
    root = Path(root)
    approvals.require(root, study_id, "J", use_git, step="run")
    why = ended(root, study_id, use_git)
    if why:
        raise StudyRefused(f"evaluation refused: {why}")
    if use_git and not gitutil.tree_clean(root):
        raise StudyRefused("git tree is not clean")
    p = _paths(root, study_id)
    if not p["reg"].exists():
        raise StudyRefused("no registration")
    reg = json.loads(p["reg"].read_text(encoding="utf-8"))
    cfg = load_study(root, study_id)
    if material(root, study_id) != reg["material"]:
        raise StudyRefused("registered material changed (code, files or environment)")
    integrity.require_t7_intact(root, cfg)
    access_log.verify(root, study_id, use_git)
    if not reg["approval"]["issued"]:
        raise StudyRefused("no approval phrase has been issued")
    if hashlib.sha256(phrase.encode()).hexdigest() != reg["approval"]["phrase_sha256"]:
        raise StudyRefused("approval phrase does not match the registration")
    when = gitutil.first_commit_time(root, str(p["reg"].relative_to(root))) if use_git else None
    commit_time = datetime.fromisoformat(when or reg["registered_utc"])
    window = evaluation_window(commit_time, cfg.embargo_sessions, cfg.new_data_first_bar)
    first = datetime.fromisoformat(window["first_evaluation_row"]).date()
    integrity.overlap_check(
        cfg, first, StudyContext(root, study_id, use_git).development_outcome_max()
    )
    return reg, window


def evaluate(
    root: Path, study_id: str, phrase: str, run: Callable[..., dict], use_git: bool = True
) -> Path:
    root = Path(root)
    reg, window = preflight(root, study_id, phrase, use_git)
    p = _paths(root, study_id)
    fd = os.open(p["lock"], os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    with os.fdopen(fd, "w") as fh:
        fh.write(
            json.dumps({"started_utc": _now(), "registration_id": reg["registration_id"]}) + "\n"
        )
    access_log.append(root, study_id, "evaluation_lock", registration_id=reg["registration_id"])
    if use_git:
        rels = [
            str(p["lock"].relative_to(root)),
            str(access_log.log_path(root, study_id).relative_to(root)),
        ]
        ok = gitutil.git(root, "add", *rels).returncode == 0 and (
            gitutil.git(
                root,
                "commit",
                "-m",
                f"{study_id} evaluation lock {reg['registration_id']}",
                "--",
                *rels,
            ).returncode
            == 0
        )
        if not ok:
            raise StudyRefused("could not commit the lock; nothing was loaded (lock kept)")
    with access.granted("evaluator", study_id):
        result = dict(run(root=root, registration=reg, window=window))
    result |= FIXED_RESULT_FIELDS | {
        "study_id": study_id,
        "registration_id": reg["registration_id"],
        "evaluation_window": window,
        "finished_utc": _now(),
    }
    p["result"].write_text(
        json.dumps(result, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8"
    )
    access_log.append(
        root,
        study_id,
        "evaluation_result",
        sha256=hashlib.sha256(p["result"].read_bytes()).hexdigest(),
    )
    return p["result"]
