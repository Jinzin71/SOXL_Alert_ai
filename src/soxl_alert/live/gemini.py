"""Gemini REST client (generateContent), text in / text out, no tools (decision record 23-3).

Model from ``GEMINI_MODEL``; default ``gemini-3.6-flash``, the model badged "Stable" among the
Flash models on Google's models page (https://aistudio.google.com/docs/models, formerly
ai.google.dev/gemini-api/docs/models, read 2026-11-09). The key goes in the ``x-goog-api-key``
header, never in the URL. One retry after a failure or timeout; then ``GeminiUnavailable``.
Every error message is masked.

Response handling (decision record 27; Gemini API reference
https://ai.google.dev/api/generate-content and thinking guide
https://ai.google.dev/gemini-api/docs/thinking, both read 2026-11-09):
- parts marked ``thought: true`` are not part of the answer and are dropped;
- ``thinkingConfig.thinkingLevel`` ("Recommended for Gemini 3 or later models. Use with earlier
  models results in an error.") is set to the lowest level the thinking guide lists for the model;
  for a model not in that table nothing is sent;
- ``responseMimeType: application/json`` ("JSON response in the response candidates");
- ``finishReason`` and ``usageMetadata.thoughtsTokenCount`` are returned in the usage record.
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
DOCS = (
    "https://ai.google.dev/api/generate-content and https://ai.google.dev/gemini-api/docs/thinking "
    "(read 2026-11-09)"
)
# Lowest thinking level per model, from the thinking guide's "Levels Supported" table.
MINIMAL_MODELS = frozenset(
    {
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-3.1-flash-lite-image",
    }
)
LOW_MODELS = frozenset(
    {"gemini-3.8-flash", "gemini-4-argon", "gemini-3.1-pro-preview", "gemini-3-pro-preview"}
)
TRUNCATED = "MAX_TOKENS"


class GeminiUnavailable(RuntimeError):
    pass


def model_name(env=None) -> str:
    return (env if env is not None else os.environ).get("GEMINI_MODEL") or DEFAULT_MODEL


def http_post(url: str, body: bytes, headers: dict, timeout: float) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https host)
        return r.read()


def thinking_level(model: str) -> str | None:
    """The lowest documented thinking level for ``model``; None (send nothing) if unknown."""
    if model in MINIMAL_MODELS:
        return "MINIMAL"
    if model in LOW_MODELS:
        return "LOW"
    return None


def request_body(prompt: str, max_output_tokens: int, model: str) -> dict:
    cfg = {
        "maxOutputTokens": max_output_tokens,
        "temperature": 0.2,
        "responseMimeType": "application/json",
    }
    level = thinking_level(model)
    if level is not None:
        cfg["thinkingConfig"] = {"thinkingLevel": level}
    return {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}


def parse_response(doc: dict) -> tuple[str, dict]:
    """(answer text without thought parts, usage record)."""
    cand = doc["candidates"][0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    u = doc.get("usageMetadata", {})
    usage = {
        "prompt_tokens": u.get("promptTokenCount"),
        "output_tokens": u.get("candidatesTokenCount"),
        "thinking_tokens": u.get("thoughtsTokenCount"),
        "total_tokens": u.get("totalTokenCount"),
        "finish_reason": cand.get("finishReason"),
        "thought_parts_dropped": sum(1 for p in parts if p.get("thought")),
    }
    return text, usage


def generate(prompt: str, max_output_tokens: int, env=None, post=http_post) -> tuple[str, dict]:
    """Returns (text, usage). Raises GeminiUnavailable (masked) after one retry."""
    key = secrets.get("GEMINI_API_KEY", env)
    model = model_name(env)
    body = json.dumps(request_body(prompt, max_output_tokens, model)).encode()
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    last = None
    for _ in range(1 + RETRIES):
        try:
            doc = json.loads(post(ENDPOINT.format(model=model), body, headers, TIMEOUT_S))
            text, usage = parse_response(doc)
            usage["model"] = model
            usage["max_output_tokens"] = max_output_tokens
            return text, usage
        except Exception as e:  # noqa: BLE001 (masked and re-raised below)
            last = secrets.safe(e, env)
    raise GeminiUnavailable(f"Gemini call failed after {1 + RETRIES} tries: {last}")
