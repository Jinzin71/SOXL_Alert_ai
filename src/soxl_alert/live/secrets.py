"""The three operational secrets (decision record 23-4), read from the environment only.

GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID come from environment variables (GitHub
Actions secrets in the workflow). They are never written to files, logs or exception messages:
``mask`` replaces every occurrence of a secret value (and Telegram's /bot<token>/ URL form) with a
fixed marker, and ``SafeError`` carries only masked text.
"""

from __future__ import annotations

import os
import re

NAMES = ("GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
MARK = "***"
_BOT_URL = re.compile(r"/bot[^/\s]+/")


class MissingSecret(RuntimeError):
    pass


class SafeError(RuntimeError):
    """An error whose message has been masked."""


def get(name: str, env=None) -> str:
    if name not in NAMES:
        raise ValueError(f"{name} is not an allowed secret")
    v = (env if env is not None else os.environ).get(name, "")
    if not v:
        raise MissingSecret(f"{name} is not set")
    return v


def values(env=None) -> list[str]:
    e = env if env is not None else os.environ
    return [e[n] for n in NAMES if e.get(n)]


def mask(text, env=None) -> str:
    s = str(text)
    for v in sorted(values(env), key=len, reverse=True):
        if len(v) >= 4:
            s = s.replace(v, MARK)
    return _BOT_URL.sub(f"/bot{MARK}/", s)


def safe(exc: BaseException, env=None) -> SafeError:
    """A masked copy of an exception (type name kept, message masked, no chained cause)."""
    return SafeError(mask(f"{type(exc).__name__}: {exc}", env))
