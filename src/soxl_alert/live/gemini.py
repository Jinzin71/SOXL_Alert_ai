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

Decision record 35: one run sends at most ``REQUEST_CAP`` (12) HTTP requests (``GeminiBudget``).

Decision record 36: a call waits up to 90 s for a reply (``TIMEOUT_S``). A 503 and a timeout are
treated alike: they wait ``retryDelay`` (capped at 90 s) or 15, 30, then 60 s, at most three more
tries per call. All waiting of a run (429, 503, timeout) shares a 360 s budget, and a run's Gemini
time is capped at 15 minutes (``RUN_DEADLINE_S``), which keeps the workflow inside its 30-minute
timeout. The fallback model (``GEMINI_FALLBACK_MODEL``, default ``gemini-3.5-flash-lite``) takes
over the rest of the run once the primary has spent half the budget on 503 / timeout waits, or
when one call has used all three waits; never on a 429.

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
# Decision record 36: 60 -> 90 s (the 2026-11-19 call had no reply within 60 s; a normal reply at
# the lowest thinking level takes seconds).
TIMEOUT_S = 90
RETRIES = 1
# Decision record 36: "Stable" Flash-family model on the official models page
# (https://aistudio.google.com/docs/models, read 2026-11-21); thinking level minimal is listed for
# it. Free tier: "Free of charge" on the pricing page; the docs give no free-tier RPM / RPD numbers
# ("can be viewed in Google AI Studio", https://aistudio.google.com/docs/rate-limits).
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash-lite"
FALLBACK_SOURCE = (
    "https://aistudio.google.com/docs/models (Stable), https://aistudio.google.com/docs/pricing "
    "(free tier: Free of charge), https://aistudio.google.com/docs/rate-limits (limits shown in "
    "AI Studio only); read 2026-11-21"
)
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
WAIT_BUDGET_S = 360.0  # all waiting in one run (decision record 36; 240 s before)
MIN_INTERVAL_S = 4.0
UNAVAILABLE_WAITS_S = (15.0, 30.0, 60.0)  # a 503 / timeout without retryDelay (record 36)
RUN_DEADLINE_S = 900.0  # a run's Gemini time, timeouts included (decision record 36)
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


def fallback_model(env=None) -> str | None:
    """``GEMINI_FALLBACK_MODEL``, else the default; "none" turns the fallback off."""
    v = (env if env is not None else os.environ).get(
        "GEMINI_FALLBACK_MODEL"
    ) or DEFAULT_FALLBACK_MODEL
    return None if v.strip().lower() == "none" else v.strip()


def is_timeout(e: BaseException) -> bool:
    """A reply not received in time (read timeout, or a connect timeout wrapped in URLError)."""
    if isinstance(e, TimeoutError):
        return True
    return isinstance(e, urllib.error.URLError) and isinstance(e.reason, TimeoutError)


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
        self.busy_waited = 0.0  # 503 / timeout waits on the primary model (decision record 36)
        self.busy = 0
        self.timeouts = 0
        self.errors: list[dict] = []
        self._last: float | None = None
        self._start: float | None = None
        self.primary = model_name(env)
        self.fallback = fallback_model(env)
        if self.fallback == self.primary:
            self.fallback = None
        self.model = self.primary
        self.switch: dict | None = None

    def _pace(self) -> None:
        if self._last is not None:
            gap = self.min_interval - (self.clock() - self._last)
            if gap > 0:
                self.sleep(gap)
        self._last = self.clock()

    def _to_fallback(self, why: str) -> bool:
        """Switch the rest of the run to the fallback model (once); False if there is none."""
        if self.fallback is None or self.model != self.primary:
            return False
        self.model = self.fallback
        self.switch = {
            "from": self.primary,
            "to": self.fallback,
            "at_request": self.requests + 1,
            "reason": why,
            "busy_waited_s": round(self.busy_waited, 1),
        }
        return True

    def stats(self) -> dict:
        return {
            "requests": self.requests,
            "rate_limited": self.rate_limited,
            "busy": self.busy,
            "timeouts": self.timeouts,
            "primary_model": self.primary,
            "fallback_model": self.fallback,
            "fallback_used": self.switch,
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
        headers = {"Content-Type": "application/json", "x-goog-api-key": key}
        failures, rate_retries, busy_retries, last = 0, 0, 0, None
        if self._start is None:
            self._start = self.clock()
        while True:
            if self.requests >= self.max_requests:
                raise GeminiBudget(f"Gemini request cap {self.max_requests} reached")
            if self.clock() - self._start > RUN_DEADLINE_S:
                raise GeminiUnavailable(
                    f"Gemini run time cap {RUN_DEADLINE_S:.0f} s reached (decision record 36)"
                )
            model = self.model
            body = json.dumps(request_body(prompt, max_output_tokens, model)).encode()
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
                diag = parse_error(e.code, _body(e), env) if e.code in DIAGNOSED else {}
                if diag:
                    self.errors.append({**diag, "model": model})
                if e.code == 429:  # a quota: never a reason to change model (record 36)
                    self.rate_limited += 1
                    wait = self._rate_wait(diag, rate_retries)
                    rate_retries += 1
                    self.sleep(wait)
                    self.waited += wait
                    continue
                if e.code == 503:
                    self.busy += 1
                    busy_retries = self._busy(diag, busy_retries, last, "503")
                    continue
            except Exception as e:  # noqa: BLE001 (masked and re-raised below)
                last = secrets.safe(e, env)
                if is_timeout(e):
                    self.timeouts += 1
                    self.errors.append({"timeout_s": TIMEOUT_S, "model": model})
                    busy_retries = self._busy({}, busy_retries, last, "timeout")
                    continue
            failures += 1
            if failures > RETRIES:
                raise GeminiUnavailable(f"Gemini call failed after {failures} tries: {last}")

    def _busy(self, diag: dict, done: int, last, what: str) -> int:
        """After a 503 or a timeout: wait, or move to the fallback model, or give up. Returns the
        call's wait count to use next (decision record 36)."""
        if done >= len(UNAVAILABLE_WAITS_S):
            if self._to_fallback(f"{what}: one call used all {done} waits"):
                return 0  # the same call, again, on the fallback model
            raise GeminiUnavailable(
                f"Gemini call failed after {done} waits on {what}: {last}", diag
            )
        d = diag.get("retry_delay_s")
        wait = min(d, RETRY_DELAY_CAP_S) if d is not None else UNAVAILABLE_WAITS_S[done]
        if self.waited + wait > WAIT_BUDGET_S:
            if self._to_fallback(f"{what}: the wait budget would be passed"):
                return 0
            raise GeminiUnavailable(
                f"Gemini {what}: waiting {wait:.0f} s more would pass the "
                f"{WAIT_BUDGET_S:.0f} s budget",
                diag,
            )
        self.sleep(wait)
        self.waited += wait
        if self.model == self.primary:
            self.busy_waited += wait
            half = self.busy_waited >= WAIT_BUDGET_S / 2
            if half and self._to_fallback(f"{what}: half the wait budget spent on the primary"):
                return 0  # the fallback starts its own count of waits
        return done + 1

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
