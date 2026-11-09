"""Telegram Bot API sendMessage (decision record 23-4). The token is part of Telegram's URL, so
no URL or raw exception text ever leaves this module unmasked."""

from __future__ import annotations

import json
import urllib.request

from soxl_alert.live import secrets

MAX_CHARS = 4000
TIMEOUT_S = 30


class TelegramError(RuntimeError):
    pass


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
    except Exception as e:  # noqa: BLE001
        raise TelegramError(str(secrets.safe(e, env))) from None
    if not doc.get("ok"):
        raise TelegramError(secrets.mask(f"Telegram refused: {doc.get('description')}", env))
    return {"ok": True, "message_id": doc.get("result", {}).get("message_id")}
