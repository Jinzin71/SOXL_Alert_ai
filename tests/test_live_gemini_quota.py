"""Gemini 429 handling (decision record 34): the error body is read and recorded, a rate 429 waits
retryDelay (capped) or 20 / 40 s within a 240 s budget per run, a daily quota gives up at once,
consecutive calls are paced, and the three 'none' texts. Mock transport only: no real Gemini call
and no real waiting."""

import io
import json
import urllib.error

import pytest
import test_live_briefing as TB
from test_live_briefing import ENV, ok_post, run

from soxl_alert.live import brief as LB
from soxl_alert.live import debate as DB
from soxl_alert.live import gemini, livelog

root, cfg = TB.root, TB.cfg  # fixtures

OK = {
    "candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": "STOP"}],
    "usageMetadata": {},
}


def http_error(code, body):
    """A factory: each call is a fresh HTTPError (its body can be read once, as in urllib)."""
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()

    def make():
        return urllib.error.HTTPError(
            gemini.ENDPOINT, code, "Too Many Requests", {}, io.BytesIO(raw)
        )

    return make


METRIC = "generativelanguage.googleapis.com/generate_content_free_tier_requests"


def rate_body(delay=None, quota_id="GenerateRequestsPerMinutePerProjectPerModel-FreeTier"):
    details = [
        {
            "@type": gemini.QUOTA_TYPE,
            "violations": [
                {
                    "quotaMetric": METRIC,
                    "quotaId": quota_id,
                }
            ],
        }
    ]
    if delay is not None:
        details.append({"@type": gemini.RETRY_TYPE, "retryDelay": delay})
    return {
        "error": {
            "code": 429,
            "message": f"You exceeded your current quota. key {ENV['GEMINI_API_KEY']}",
            "status": "RESOURCE_EXHAUSTED",
            "details": details,
        }
    }


class Clock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def transport(answers, clock=None, seen=None):
    """Answer each POST with the next of ``answers``; an exception (or a factory of one) is
    raised; the last answer repeats."""
    queue = list(answers)

    def post(url, body, headers, timeout):
        if seen is not None:
            seen.append(clock.now() if clock else None)
        a = queue.pop(0) if len(queue) > 1 else queue[0]
        a = a() if callable(a) else a
        if isinstance(a, BaseException):
            raise a
        return json.dumps(a).encode()

    return post


def client(answers, env=ENV, seen=None):
    c = Clock()
    return gemini.Client(env, transport(answers, c, seen), c.sleep, c.now), c


# ----------------------------------------------------------------------------- waits
def test_a_429_with_retry_delay_waits_that_long_then_succeeds():
    cl, c = client([http_error(429, rate_body("17s")), OK])
    text, _ = cl("p", 10)
    assert text == "{}" and c.sleeps == [17.0]
    s = cl.stats()
    assert s["requests"] == 2 and s["rate_limited"] == 1 and s["waited_s"] == 17.0
    e = s["errors"][0]
    assert e["http_status"] == 429 and e["status"] == "RESOURCE_EXHAUSTED" and e["code"] == 429
    assert e["retry_delay"] == "17s" and e["quota"][0]["quota_id"].startswith("GenerateRequests")
    assert ENV["GEMINI_API_KEY"] not in json.dumps(s)  # the message is masked
    assert e["message"] == "You exceeded your current quota. key ***"


def test_a_long_retry_delay_is_capped_at_90_seconds():
    cl, c = client([http_error(429, rate_body("300s")), OK])
    cl("p", 10)
    assert c.sleeps == [90.0]


def test_without_retry_delay_the_waits_are_20_then_40_then_give_up():
    cl, c = client([http_error(429, rate_body())])
    with pytest.raises(gemini.GeminiQuota) as e:
        cl("p", 10)
    assert e.value.kind == "quota_rate" and c.sleeps == [20.0, 40.0]
    assert cl.stats()["requests"] == 3 and cl.stats()["rate_limited"] == 3


def test_a_429_body_that_is_not_json_still_waits_with_fields_none():
    cl, c = client([http_error(429, b"<html>Too Many</html>"), OK])
    cl("p", 10)
    e = cl.stats()["errors"][0]
    assert c.sleeps == [20.0] and e["body_json"] is False
    assert e["status"] is None and e["quota"] == [] and e["retry_delay"] is None
    assert "없음" in LB.gemini_error_text(e)


def test_a_daily_quota_gives_up_without_waiting():
    q = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
    cl, c = client([http_error(429, rate_body("30s", quota_id=q)), OK])
    with pytest.raises(gemini.GeminiQuota) as e:
        cl("p", 10)
    assert e.value.kind == "quota_daily" and c.sleeps == [] and cl.stats()["requests"] == 1
    # the documented form: error.code "quota_exceeded"
    doc = {"error": {"code": "quota_exceeded", "message": "You have exceeded your daily quota."}}
    cl2, c2 = client([http_error(429, doc), OK])
    with pytest.raises(gemini.GeminiQuota) as e2:
        cl2("p", 10)
    assert e2.value.kind == "quota_daily" and c2.sleeps == []


def test_the_wait_budget_is_per_run_and_capped_at_360_seconds():
    # decision record 36 (240 s before): five calls in one run, each hitting 429 with retryDelay
    # 90 s: four waits make 360 s, the fifth would pass it, so the run gives up without waiting it
    cl, c = client([http_error(429, rate_body("90s")), OK])
    cl("p", 10)
    for _ in range(3):
        cl.post = transport([http_error(429, rate_body("90s")), OK], c)
        cl("p", 10)
    cl.post = transport([http_error(429, rate_body("90s")), OK], c)
    with pytest.raises(gemini.GeminiQuota) as e:
        cl("p", 10)
    assert e.value.kind == "quota_rate" and "budget" in str(e.value)
    assert [s for s in c.sleeps if s >= 20] == [90.0] * 4 and cl.waited == 360.0
    assert cl.switch is None  # a 429 never moves the run to the fallback model


def test_a_503_waits_15_30_60_seconds_then_gives_up_and_is_diagnosed():
    # decision record 36 (10 / 20 s under record 35); the fallback model is off here
    body = {"error": {"code": 503, "message": "overloaded", "status": "UNAVAILABLE"}}
    cl, c = client([http_error(503, body)], env={**ENV, "GEMINI_FALLBACK_MODEL": "none"})
    with pytest.raises(gemini.GeminiUnavailable) as e:
        cl("p", 10)
    assert not isinstance(e.value, gemini.GeminiQuota) and "503" in str(e.value)
    assert [s for s in c.sleeps if s >= 10] == [15.0, 30.0, 60.0] and cl.waited == 105.0
    assert cl.stats()["rate_limited"] == 0 and cl.stats()["requests"] == 4
    assert [x["status"] for x in cl.stats()["errors"]] == ["UNAVAILABLE"] * 4


# ----------------------------------------------------------------------------- pacing
def test_consecutive_calls_are_at_least_4_seconds_apart():
    seen = []
    cl, c = client([OK], seen=seen)
    for _ in range(3):
        cl("p", 10)
    assert [b - a for a, b in zip(seen, seen[1:], strict=False)] == [4.0, 4.0]


def test_the_interval_follows_the_environment_variable():
    seen = []
    cl, _ = client([OK], env={**ENV, "GEMINI_MIN_INTERVAL_S": "1.5"}, seen=seen)
    cl("p", 10)
    cl("p", 10)
    assert seen[1] - seen[0] == 1.5
    assert gemini.min_interval({"GEMINI_MIN_INTERVAL_S": "x"}) == 4.0
    assert gemini.min_interval({"GEMINI_MIN_INTERVAL_S": "-1"}) == 4.0
    assert gemini.min_interval({"GEMINI_MIN_INTERVAL_S": ""}) == 4.0
    assert gemini.min_interval({"GEMINI_MIN_INTERVAL_S": "0"}) == 0.0


def test_pacing_does_not_wait_when_the_gap_is_already_long():
    seen = []
    cl, c = client([OK], seen=seen)
    cl("p", 10)
    c.t += 10
    cl("p", 10)
    assert c.sleeps == []


# ----------------------------------------------------------------------------- display and log
def quota_generate(kind):
    cl, _ = client(
        [
            http_error(
                429,
                rate_body(
                    "30s",
                    quota_id="GenerateRequestsPerDayPerProjectPerModel-FreeTier"
                    if kind == "daily"
                    else "GenerateRequestsPerMinutePerProjectPerModel-FreeTier",
                ),
            )
        ]
    )
    return cl


@pytest.mark.parametrize(
    "kind,text",
    [("daily", "없음 (Gemini 일일 한도)"), ("rate", "없음 (Gemini 사용량 한도)")],
)
def test_the_none_text_names_the_quota(root, cfg, kind, text):
    res = run(root, cfg, send=True, post=ok_post([]), use_llm=True, generate=quota_generate(kind))
    assert res["status"] == "BRIEFED" and text in res["message"]
    assert "AI 토론" in res["message"] and "3일 내 큰 변동 경보" in res["message"]  # numbers stay
    out = json.loads(open(res["json"], encoding="utf-8").read())
    g = out["commentary"]["gemini"]
    assert out["commentary"]["code"] == f"quota_{kind}" and g["rate_limited"] >= 1
    assert g["errors"][0]["quota"][0]["quota_id"]
    assert "Gemini 마지막 오류: HTTP 429" in res["commentary_summary"]
    assert "status RESOURCE_EXHAUSTED" in res["commentary_summary"]
    brief = [e for e in livelog.entries(root / livelog.REL) if e["kind"] == "brief"][0]
    assert brief["gemini_429"] == g["rate_limited"] and brief["gemini_requests"] == g["requests"]
    rep = livelog.report(root / livelog.REL)
    assert rep["gemini_by_date"] == {
        brief["date"]: {"requests": g["requests"], "rate_limited": g["rate_limited"]}
    }


def test_other_failures_keep_the_old_text():
    assert LB.WHY_KO["unavailable"] == "LLM 호출 실패"
    msg = LB.message(
        {"as_of": "2026-11-10", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None},
        {},
        None,
        {"valid": False, "code": "unavailable"},
    )
    assert "없음 (LLM 호출 실패)" in msg


def test_debate_uses_one_client_per_run(monkeypatch):
    made = []

    class Fake:
        def __init__(self, env=None):
            made.append(env)

        def __call__(self, p, n, env=None):
            raise gemini.GeminiQuota("daily", "quota_daily")

        def stats(self):
            return {"requests": 1, "rate_limited": 1, "waited_s": 0.0}

    monkeypatch.setattr(gemini, "Client", Fake)
    facts = {"stage": "정상", "technical": [], "quant": {}, "regime": {}}
    r = DB.run(facts, env=ENV)
    assert len(made) == 1 and r["code"] == "quota_daily" and r["gemini"]["rate_limited"] == 1


def test_the_workflow_allows_for_the_waits():
    import yaml
    from conftest import ROOT

    wf = yaml.safe_load((ROOT / ".github/workflows/live-brief.yml").read_text())
    job = wf["jobs"]["brief"]
    assert job["timeout-minutes"] == 30
    assert "GEMINI_MIN_INTERVAL_S" in job["env"]
    assert gemini.WAIT_BUDGET_S == 360 and gemini.RETRY_DELAY_CAP_S == 90  # record 36
    assert "GEMINI_FALLBACK_MODEL" in job["env"]
