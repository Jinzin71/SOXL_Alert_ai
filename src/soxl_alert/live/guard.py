"""Live-data guard (decision record 23-1).

Live data may feed only operational inference and the live-log scoring. Every training-side entry
point (model fit, calibration fit, inner search, threshold choice, dataset building, frozen-model
rebuild) calls ``refuse_training``; it raises while a live session is active or when a frame given
to it is marked as live data. Live frames are marked with ``mark_live`` (``DataFrame.attrs``).
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

LIVE_DIR = Path("data/live")
_SESSION: ContextVar[bool] = ContextVar("live_session", default=False)
ATTR = "data_role"


class LiveDataMisuse(PermissionError):
    """Live data reached a training, threshold, calibration or model-selection path."""


@contextmanager
def live_session():
    token = _SESSION.set(True)
    try:
        yield
    finally:
        _SESSION.reset(token)


def active() -> bool:
    return _SESSION.get()


def mark_live(frame):
    frame.attrs[ATTR] = "live"
    return frame


def is_live(obj) -> bool:
    return getattr(obj, "attrs", {}).get(ATTR) == "live"


def refuse_training(what: str, *frames) -> None:
    if _SESSION.get():
        raise LiveDataMisuse(f"{what} is not allowed in a live session (operational data)")
    if any(is_live(f) for f in frames):
        raise LiveDataMisuse(f"{what} was given live data; live data serve inference only")


def refuse_live_path(path) -> None:
    parts = Path(path).as_posix()
    if "/data/live/" in f"/{parts}" or parts.startswith("data/live"):
        raise LiveDataMisuse(f"{path} is live data; research loaders never read data/live")
