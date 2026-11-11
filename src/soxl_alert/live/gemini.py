"""Gemini REST client (generateContent), text in / text out, no tools (decision record 23-3).

Model from ``GEMINI_MODEL``; default ``gemini-3.6-flash``, the model badged "Stable" among the
Flash models on Google's models page (https://aistudio.google.com/docs/models, formerly
ai.google.dev/gemini-api/docs/models, read 2026-11-09). The key goes in the ``x-goog-api-key``
header, never in the URL. One retry after a failure or timeout; then ``GeminiUnavailable``.
Every error message is masked.

HTTP 429 (decision record 34): the error body is read and recorded (``error.code`` / ``status`` /
``message`` and, when present, ``details`` QuotaFailure ``quotaId`` / ``quotaMetric`` and RetryInfo
``retryDelay``; the Gemini docs document only ``code`` and ``message`` -- the rest is null when
absent, never guessed). A daily quota gives up at once (``GeminiQuota`` "quota_daily"); otherwise
the client waits ``retryDelay`` (capped at 90 s) or 20 s then 40 s, at most two more calls and at
most 240 s of waiting per run (``Client``), then gives up ("quota_rate"). Consecutive calls of one
run are at least ``GEMINI_MIN_INTERVAL_S`` (default 4) seconds apart.

Decision record 35: a 503 waits ``retryDelay`` (capped at 90 s) or 10 s then 20 s, within the same
240 s budget; one run sends at most ``REQUEST_CAP`` (12) HTTP requests (``GeminiBudget``).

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
import math
import os
import time
import urllib.error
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
# decision record 34
RATE_WAITS_S = (20.0, 40.0)  # a rate 429 without retryDelay
RETRY_DELAY_CAP_S = 90.0
WAIT_BUDGET_S = 240.0  # all 429 waiting in one run
MIN_INTERVAL_S = 4.0
UNAVAILABLE_WAITS_S = (10.0, 20.0)  # a 503 without retryDelay (decision record 35)
REQUEST_CAP = 12  # HTTP requests per run (decision record 35)
DIAGNOSED = (429, 503)
DAILY_CODES = frozenset({"quota_exceeded"})  # documented: "You have exceeded your daily quota."
DAILY_MARKS = ("perday", "per_day")  # in quotaId / quotaMetric: an observed form, not documented
ERROR_DOCS = (
    "https://aistudio.google.com/docs/api-errors, https://aistudio.google.com/docs/rate-limits, "
    "https://aistudio.google.com/docs/troubleshooting, https://google.aip.dev/193 (read 2026-11-11)"
)
QUOTA_TYPE = "type.googleapis.com/google.rpc.QuotaFailure"
RETRY_TYPE = "type.googleapis.com/google.rpc.RetryInfo"


class GeminiUnavailable(RuntimeError):
    kind = "unavailable"

    def __init__(self, message: str, diagnostics: dict | None = None):
        super().__init__(message)
        self.diagnostics = diagnostics


class GeminiQuota(GeminiUnavailable):
    """A 429 the client gave up on: ``kind`` is "quota_daily" or "quota_rate"."""

    def __init__(self, message: str, kind: str, diagnostics: dict | None = None):
        super().__init__(message, diagnostics)
        self.kind = kind


class GeminiBudget(GeminiUnavailable):
    """The run's request cap would be passed (decision record 35); nothing more is sent."""

    kind = "request_cap"


def min_interval(env=None) -> float:
    raw = (env if env is not None else os.environ).get("GEMINI_MIN_INTERVAL_S")
    try:
        v = float(raw) if raw not in (None, "") else MIN_INTERVAL_S
    except ValueError:
        return MIN_INTERVAL_S
    return v if math.isfinite(v) and v >= 0 else MIN_INTERVAL_S


def _seconds(text) -> float | None:
    """A protobuf Duration as JSON ("21s", "1.5s") in seconds; None if not that form."""
    if not isinstance(text, str) or not text.endswith("s"):
        return None
    try:
        v = float(text[:-1])
    except ValueError:
        return None
    return v if math.isfinite(v) and v >= 0 else None


def parse_error(http_status: int, body: bytes | None, env=None) -> dict:
    """What an error response says, masked; a field the body does not carry is None."""
    out = {
        "http_status": http_status,
        "code": None,
        "status": None,
        "message": None,
        "quota": [],
        "retry_delay": None,
        "retry_delay_s": None,
        "body_json": False,
    }
    try:
        err = json.loads(body or b"").get("error")
    except (ValueError, AttributeError):
        return out
    if not isinstance(err, dict):
        return out
    out["body_json"] = True
    out["code"] = err.get("code")
    out["status"] = err.get("status")
    msg = err.get("message")
    out["message"] = None if msg is None else secrets.mask(str(msg), env)[:300]
    for d in err.get("details") or []:
        if not isinstance(d, dict):
            continue
        if d.get("@type") == QUOTA_TYPE:
            for v in d.get("violations") or []:
                out["quota"].append(
                    {"quota_id": v.get("quotaId"), "quota_metric": v.get("quotaMetric")}
                )
        elif d.get("@type") == RETRY_TYPE:
            out["retry_delay"] = d.get("retryDelay")
            out["retry_delay_s"] = _seconds(d.get("retryDelay"))
    return out


def is_daily(diag: dict) -> bool:
    if str(diag.get("code")) in DAILY_CODES:
        return True
    names = [
        str(q.get(k) or "") for q in diag.get("quota") or [] for k in ("quota_id", "quota_metric")
    ]
    return any(m in n.lower() for n in names for m in DAILY_MARKS)


def _body(e: urllib.error.HTTPError) -> bytes | None:
    try:
        return e.read()
    except Exception:  # noqa: BLE001 (diagnosis only)
        return None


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


class Client:
    """One run's Gemini calls: pacing, the 429 waits and their budget, and the counts."""

    def __init__(
        self,
        env=None,
        post=http_post,
        sleep=time.sleep,
        clock=time.monotonic,
        max_requests: int = REQUEST_CAP,
    ):
        self.env, self.post, self.sleep, self.clock = env, post, sleep, clock
        self.max_requests = max_requests
        self.min_interval = min_interval(env)
        self.requests = 0
        self.rate_limited = 0
        self.waited = 0.0
        self.errors: list[dict] = []
        self._last: float | None = None

    def _pace(self) -> None:
        if self._last is not None:
            gap = self.min_interval - (self.clock() - self._last)
            if gap > 0:
                self.sleep(gap)
        self._last = self.clock()

    def stats(self) -> dict:
        return {
            "requests": self.requests,
            "rate_limited": self.rate_limited,
            "waited_s": round(self.waited, 1),
            "min_interval_s": self.min_interval,
            "request_cap": self.max_requests,
            "errors": self.errors[-5:],
            "error_docs": ERROR_DOCS,
        }

    def __call__(self, prompt: str, max_output_tokens: int, env=None) -> tuple[str, dict]:
        """Returns (text, usage). Raises GeminiQuota / GeminiUnavailable (masked)."""
        env = self.env if env is None else env
        key = secrets.get("GEMINI_API_KEY", env)
        model = model_name(env)
        body = json.dumps(request_body(prompt, max_output_tokens, model)).encode()
        headers = {"Content-Type": "application/json", "x-goog-api-key": key}
        failures, rate_retries, busy_retries, last = 0, 0, 0, None
        while True:
            if self.requests >= self.max_requests:
                raise GeminiBudget(f"Gemini request cap {self.max_requests} reached")
            self._pace()
            self.requests += 1
            try:
                doc = json.loads(self.post(ENDPOINT.format(model=model), body, headers, TIMEOUT_S))
                text, usage = parse_response(doc)
                usage["model"] = model
                usage["max_output_tokens"] = max_output_tokens
                return text, usage
            except urllib.error.HTTPError as e:
                last = secrets.safe(e, env)
                if e.code in DIAGNOSED:
                    diag = parse_error(e.code, _body(e), env)
                    self.errors.append(diag)
                if e.code == 429:
                    self.rate_limited += 1
                    wait = self._rate_wait(diag, rate_retries)
                    rate_retries += 1
                    self.sleep(wait)
                    self.waited += wait
                    continue
                if e.code == 503:
                    wait = self._busy_wait(diag, busy_retries, last)
                    busy_retries += 1
                    self.sleep(wait)
                    self.waited += wait
                    continue
            except Exception as e:  # noqa: BLE001 (masked and re-raised below)
                last = secrets.safe(e, env)
            failures += 1
            if failures > RETRIES:
                raise GeminiUnavailable(f"Gemini call failed after {failures} tries: {last}")

    def _busy_wait(self, diag: dict, done: int, last) -> float:
        """Seconds to wait after a 503 (decision record 35), or GeminiUnavailable."""
        if done >= len(UNAVAILABLE_WAITS_S):
            raise GeminiUnavailable(f"Gemini call failed after {done} waits on 503: {last}", diag)
        d = diag.get("retry_delay_s")
        wait = min(d, RETRY_DELAY_CAP_S) if d is not None else UNAVAILABLE_WAITS_S[done]
        if self.waited + wait > WAIT_BUDGET_S:
            raise GeminiUnavailable(
                f"Gemini 503: waiting {wait:.0f} s more would pass the "
                f"{WAIT_BUDGET_S:.0f} s budget",
                diag,
            )
        return wait

    def _rate_wait(self, diag: dict, done: int) -> float:
        """Seconds to wait before calling again after a 429, or GeminiQuota."""
        if is_daily(diag):
            raise GeminiQuota("Gemini daily quota reached (429)", "quota_daily", diag)
        if done >= len(RATE_WAITS_S):
            raise GeminiQuota(f"Gemini still 429 after {done} waits", "quota_rate", diag)
        d = diag.get("retry_delay_s")
        wait = min(d, RETRY_DELAY_CAP_S) if d is not None else RATE_WAITS_S[done]
        if self.waited + wait > WAIT_BUDGET_S:
            raise GeminiQuota(
                f"Gemini 429: waiting {wait:.0f} s more would pass the {WAIT_BUDGET_S:.0f} s "
                f"budget ({self.waited:.0f} s waited)",
                "quota_rate",
                diag,
            )
        return wait


def generate(
    prompt: str, max_output_tokens: int, env=None, post=http_post, sleep=time.sleep
) -> tuple[str, dict]:
    """One call through a fresh ``Client`` (no pacing across calls; a run uses one Client)."""
    return Client(env, post, sleep)(prompt, max_output_tokens, env)
