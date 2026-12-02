"""Live-data guard (decision record 23-1).

Live data may feed only operational inference and the live-log scoring. Every training-side entry
point (model fit, calibration fit, inner search, threshold choice, dataset building, frozen-model
rebuild) calls ``refuse_training``; it raises while a live session is active or when a frame given
to it is marked as live data. Live frames are marked with ``mark_live`` (``DataFrame.attrs``).

Descriptive statistics (decision record 26) are the one other use: a computation named in
``DESCRIPTIVE`` calls ``allow_descriptive`` and may read live frames. Its result feeds the message,
the JSON, the LLM input and the live log only; it never reaches a stage, threshold or model, and
every training-side entry point above still refuses live data.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

LIVE_DIR = Path("data/live")
_SESSION: ContextVar[bool] = ContextVar("live_session", default=False)
ATTR = "data_role"
# Allow-list of descriptive statistics computed on live data (decision record 26).
# 26, 27, 32 ("ma20_arithmetic": the 20-day line arithmetic, a statement of arithmetic),
# 37 ("swing_conditions": the swing conditions C1-C3, a descriptive verdict),
# 38 ("bear_alert": the QQQ 5% envelope bear alert, an information-only verdict)
DESCRIPTIVE = frozenset(
    {
        "recent_next_day_frequency",
        "t7_barrier_width",
        "ma20_arithmetic",
        "swing_conditions",
        "bear_alert",
    }
)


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


def allow_descriptive(name: str, *frames) -> None:
    """Admit a descriptive statistic on live data; anything not on the allow-list is refused."""
    if name not in DESCRIPTIVE:
        raise LiveDataMisuse(f"{name} is not an allowed descriptive statistic on live data")
