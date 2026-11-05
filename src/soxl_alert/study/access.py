"""Who may open an evaluation store right now (context-local, set only by the evaluator/gate)."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from soxl_alert.study.errors import EvaluationDataSealed

EVAL_STORE_PREFIX = "soxl_alert_store_eval_"
_ACCESS: ContextVar[str | None] = ContextVar("study_eval_access", default=None)


def study_of_eval_path(path: str | Path) -> str | None:
    """The study id when ``path`` lies in an evaluation store, else None."""
    for part in Path(path).parts:
        if part.startswith(EVAL_STORE_PREFIX):
            return part[len(EVAL_STORE_PREFIX) :]
    return None


def require_access(path: str | Path) -> None:
    """Called by the store loader for every file and manifest it opens."""
    study = study_of_eval_path(path)
    if study is None:
        return
    holder = _ACCESS.get()
    if holder not in (f"evaluator:{study}", f"gate:{study}"):
        raise EvaluationDataSealed(
            f"evaluation store of study {study} is sealed: only the registered evaluator or the "
            "approved sample gate may open it"
        )


@contextmanager
def granted(kind: str, study_id: str):
    """Internal: used by ``evaluator.evaluate`` and ``gate.sample_gate`` after their checks."""
    if kind not in ("evaluator", "gate"):
        raise ValueError(kind)
    token = _ACCESS.set(f"{kind}:{study_id}")
    try:
        yield
    finally:
        _ACCESS.reset(token)
