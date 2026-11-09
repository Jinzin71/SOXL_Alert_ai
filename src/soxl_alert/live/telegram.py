"""Telegram Bot API sendMessage (decision record 23-4). The token is part of Telegram's URL, so
no URL or raw exception text ever leaves this module unmasked.

On an HTTP error the body's Telegram ``description`` is read into the error (masked), and the
common 403 / 400 causes get a Korean hint (decision record 27) that the CLI prints as an Actions
``::error::`` line: a failed Telegram cannot carry its own diagnosis.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from soxl_alert.live import secrets

MAX_CHARS = 4000
TIMEOUT_S = 30


# (HTTP status, words of Telegram's description) -> hint (decision record 27)
HINTS = (
    (
        403,
        "bot can't initiate conversation",
        "봇 대화창에서 Start(시작)를 누르지 않았다. 봇에게 먼저 /start를 보낸다.",
    ),
    (
        403,
        "bots can't send messages to bots",
        "TELEGRAM_CHAT_ID에 봇 자신의 id가 들어 있다. 사용자(또는 그룹)의 chat id로 바꾼다.",
    ),
    (
        403,
        "bot was blocked by the user",
        "사용자가 봇을 차단했다. 텔레그램에서 봇 차단을 해제한다.",
    ),
    (400, "chat not found", "TELEGRAM_CHAT_ID가 틀렸다(없는 대화). chat id를 다시 확인한다."),
)


class TelegramError(RuntimeError):
    pass


def hint(status: int | None, description: str | None) -> str | None:
    d = (description or "").lower()
    for code, words, text in HINTS:
        if status == code and words in d:
            return text
    return None


def hint_from_text(text: str) -> str | None:
    """The hint for an error message written by ``send`` ("Telegram HTTP <code>: <description>")."""
    m = re.search(r"Telegram HTTP (\d{3}): (.*)", text)
    return hint(int(m.group(1)), m.group(2)) if m else None


def _http_error(e: urllib.error.HTTPError, env) -> TelegramError:
    desc = None
    try:
        desc = json.loads(e.read() or b"{}").get("description")
    except Exception:  # noqa: BLE001 (no readable body: the status alone is reported)
        desc = None
    return TelegramError(secrets.mask(f"Telegram HTTP {e.code}: {desc or e.reason}", env))


def http_post(url: str, body: bytes, headers: dict, timeout: float) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https host)
        return r.read()


def send(text: str, env=None, post=http_post) -> dict:
    token = secrets.get("TELEGRAM_BOT_TOKEN", env)
    chat = secrets.get("TELEGRAM_CHAT_ID", env)
    if len(text) > MAX_CHARS:
        raise TelegramError(f"message longer than {MAX_CHARS} characters")
    body = json.dumps({"chat_id": chat, "text": text, "disable_web_page_preview": True}).encode()
    try:
        doc = json.loads(
            post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                body,
                {"Content-Type": "application/json"},
                TIMEOUT_S,
            )
        )
    except urllib.error.HTTPError as e:
        raise _http_error(e, env) from None
    except Exception as e:  # noqa: BLE001
        raise TelegramError(str(secrets.safe(e, env))) from None
    if not doc.get("ok"):
        code, desc = doc.get("error_code"), doc.get("description")
        raise TelegramError(secrets.mask(f"Telegram HTTP {code}: {desc}", env))
    return {"ok": True, "message_id": doc.get("result", {}).get("message_id")}
