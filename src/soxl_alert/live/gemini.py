"""Gemini REST client (generateContent), text in / text out, no tools (decision record 23-3).

Model from ``GEMINI_MODEL``; default ``gemini-3.6-flash``, the model badged "Stable" among the
Flash models on Google's models page (https://aistudio.google.com/docs/models, formerly
ai.google.dev/gemini-api/docs/models, read 2026-11-09). The key goes in the ``x-goog-api-key``
header, never in the URL. One retry after a failure or timeout; then ``GeminiUnavailable``.
Every error message is masked.
"""

from __future__ import annotations

import json
import os
import urllib.request

from soxl_alert.live import secrets

DEFAULT_MODEL = "gemini-3.6-flash"
MODEL_SOURCE = "https://aistudio.google.com/docs/models (read 2026-11-09): stable Flash model"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_S = 60
RETRIES = 1


class GeminiUnavailable(RuntimeError):
    pass


def model_name(env=None) -> str:
    return (env if env is not None else os.environ).get("GEMINI_MODEL") or DEFAULT_MODEL


def http_post(url: str, body: bytes, headers: dict, timeout: float) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https host)
        return r.read()


def generate(prompt: str, max_output_tokens: int, env=None, post=http_post) -> tuple[str, dict]:
    """Returns (text, usage). Raises GeminiUnavailable (masked) after one retry."""
    key = secrets.get("GEMINI_API_KEY", env)
    model = model_name(env)
    body = json.dumps(
        {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_output_tokens, "temperature": 0.2},
        }
    ).encode()
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    last = None
    for _ in range(1 + RETRIES):
        try:
            doc = json.loads(post(ENDPOINT.format(model=model), body, headers, TIMEOUT_S))
            parts = doc["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
            u = doc.get("usageMetadata", {})
            usage = {
                "prompt_tokens": u.get("promptTokenCount"),
                "output_tokens": u.get("candidatesTokenCount"),
                "total_tokens": u.get("totalTokenCount"),
                "finish_reason": doc["candidates"][0].get("finishReason"),
            }
            return text, usage
        except Exception as e:  # noqa: BLE001 (masked and re-raised below)
            last = secrets.safe(e, env)
    raise GeminiUnavailable(f"Gemini call failed after {1 + RETRIES} tries: {last}")
