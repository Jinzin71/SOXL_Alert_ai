"""live-v12 (decision record 36): the 20-day line line without a flip is the direction alone and
the LLM gets the assumed-path phrase only with a flip (no quote duty); Gemini overload handling
(90 s timeout, 503 / timeout waits 15 / 30 / 60 s, 360 s budget, the fallback model, never on a
429, a 15-minute run cap); the AI 토론 follow-up of a 503 / timeout day. Mock transport and mock
models only: no real Gemini call and no real waiting."""

import json
import urllib.error

import numpy as np
import pandas as pd
import pytest
import test_live_briefing as TB
import test_live_v11 as V11
from test_live_briefing import ok_post, run
from test_live_gemini_quota import OK, Clock, http_error, rate_body

from soxl_alert.live import brief as LB
from soxl_alert.live import debate as DB
from soxl_alert.live import gemini, livelog
from soxl_alert.live import ma20 as M

root, cfg = TB.root, TB.cfg  # fixtures
b12 = V11.b12
ENV = {**TB.ENV, "GEMINI_MODEL": "gemini-3.6-flash"}
BUSY = {"error": {"code": 503, "message": "The model is overloaded.", "status": "UNAVAILABLE"}}


# ----------------------------------------------------------------------------- 20-day line
def series(state, flip):
    """A close series whose last row has the given state and flip (searched on a seeded walk)."""
    rng = np.random.default_rng(3)
    c = pd.Series(
        40 * np.exp(np.cumsum(rng.normal(0, 0.03, 900))),
        index=pd.bdate_range("2020-01-02", periods=900),
    )
    for t in range(60, 900):
        info = M.compute(c.iloc[: t + 1])
        if info and info["state"] == state and (info["flip_days"] is not None) == flip:
            return c.iloc[: t + 1], info
    raise AssertionError("no such day in the walk")


def test_the_line_without_a_flip_is_the_direction_alone():
    _, down = series(-1, False)
    assert down["line"] == "20일선: 하락 중"
    _, up = series(1, False)
    assert up["line"] == "20일선: 상승 중"
    _, flip = series(-1, True)
    n = flip["flip_days"]
    assert flip["line"] == f"20일선: 하락 중 · 가격이 그대로면 {n}일 뒤 상승 전환 (산술, 예측 아님)"
    assert M.line({"state": 0, "flip_days": None}) == "20일선: 보합"
    assert "10일 안 전환 없음" in down["phrase"]  # kept for the JSON and the scoring


def test_the_llm_gets_the_phrase_only_with_a_flip():
    _, down = series(-1, False)
    assert M.llm_item(down) == {"name": "20일선 산술", "direction": "하락 중"}
    _, flip = series(-1, True)
    assert M.llm_item(flip) == {
        "name": "20일선 산술",
        "direction": "하락 중",
        "flip_days": flip["flip_days"],
        "phrase": flip["phrase"],
    }


def test_the_turn_price_level_is_the_lowest_leaving_mean_when_falling():
    c, down = series(-1, False)
    lv = down["turn_price_level"]
    x = c.to_numpy()
    n = len(x)
    means = [round(float(x[n - 1 + j - 24 : n + j - 20].mean()), 2) for j in range(1, 11)]
    assert [m["mean"] for m in lv["window_means"]] == means
    assert lv["level"] == min(means) and lv["last_close"] == round(float(x[-1]), 2)
    assert lv["level"] > lv["last_close"]  # no flip in 10 days: every leaving mean is above
    _, up = series(1, False)
    assert up["turn_price_level"]["level"] == max(
        m["mean"] for m in up["turn_price_level"]["window_means"]
    )
    rec = M.record(down)
    assert rec["turn_price_level"] == lv and "phrase" in rec


def test_no_quote_duty_and_the_paraphrase_is_still_refused():
    facts = {
        "stage": "정상",
        "technical": [
            {"name": "RSI", "value": 35.62},
            {"name": "20일선 산술", "direction": "하락 중"},
        ],
        "quant": [],
        "regime": [],
    }
    ok = "RSI가 낮은 구간이고 20일선은 하락 중입니다. 통상 약한 흐름으로 해석합니다."
    assert DB.check_v6(ok, facts, "opinion", "technical") == []
    bad = "20일선은 곧 상승 전환될 것입니다."
    assert any("paraphrased" in e for e in DB.check_v6(bad, facts, "opinion", "technical"))
    flip = dict(facts, technical=[
        {"name": "20일선 산술", "direction": "하락 중", "flip_days": 3,
         "phrase": "가격이 그대로면 3일 뒤 상승 전환"},
    ])  # fmt: skip
    quoted = "20일선 산술은 '가격이 그대로면 3일 뒤 상승 전환'입니다."
    assert DB.check_v6(quoted, flip, "opinion", "technical") == []  # still allowed, exactly
    changed = "20일선 산술은 '가격이 그대로면 3일 뒤 전환'입니다."
    assert DB.check_v6(changed, flip, "opinion", "technical")
    mandate = DB.MANDATES["technical"]
    assert "인용하지 않아도 된다" in mandate and "예: 20일선 산술은" not in mandate
    assert DB.PROMPT_VERSION == "live-v12"


def test_the_brief_message_and_llm_input_follow_the_flip(root, cfg):
    res = run(root, cfg, use_llm=True, generate=TB.echo_llm)
    out = json.loads(open(res["json"], encoding="utf-8").read())
    a = out["ma20_arithmetic"]
    line = next(x for x in res["message"].splitlines() if x.startswith("20일선:"))
    item = next(x for x in out["llm_input"]["technical"] if x["name"] == "20일선 산술")
    if a["flip_days"] is None and a["state"] != 0:
        assert line == f"20일선: {a['direction']}" and "phrase" not in item
    else:
        assert line == a["line"]
    assert "turn_price_level" in a and "past" in a  # the JSON keeps everything


# ----------------------------------------------------------------------------- Gemini overload
def by_model(answers, seen):
    """A transport answering by the model in the URL: answers[model] is a list (last repeats)."""
    queues = {m: list(v) for m, v in answers.items()}

    def post(url, body, headers, timeout):
        model = url.split("/models/")[1].split(":")[0]
        seen.append((model, timeout))
        q = queues[model]
        a = q.pop(0) if len(q) > 1 else q[0]
        a = a() if callable(a) else a
        if isinstance(a, BaseException):
            raise a
        return json.dumps(a).encode()

    return post


def client(answers, env=ENV):
    clk, seen = Clock(), []
    return gemini.Client(env, by_model(answers, seen), clk.sleep, clk.now), clk, seen


PRIMARY, FALLBACK = "gemini-3.6-flash", "gemini-3.5-flash-lite"


def test_a_503_three_waits_then_success():
    cl, clk, seen = client({PRIMARY: [http_error(503, BUSY)] * 3 + [OK]})
    text, usage = cl("p", 10)
    assert text == "{}" and usage["model"] == PRIMARY
    assert [s for s in clk.sleeps if s >= 15] == [15.0, 30.0, 60.0] and cl.waited == 105.0
    assert cl.switch is None and cl.stats()["busy"] == 3
    assert all(t == 90 for _, t in seen) and gemini.TIMEOUT_S == 90


def test_an_exhausted_call_moves_to_the_fallback_model():
    cl, clk, seen = client({PRIMARY: [http_error(503, BUSY)], FALLBACK: [OK]})
    text, usage = cl("p", 10)
    assert usage["model"] == FALLBACK and [m for m, _ in seen] == [PRIMARY] * 4 + [FALLBACK]
    sw = cl.stats()["fallback_used"]
    assert sw["from"] == PRIMARY and sw["to"] == FALLBACK and "all 3 waits" in sw["reason"]
    cl("p", 10)  # the rest of the run stays on the fallback
    assert seen[-1][0] == FALLBACK


def test_half_the_budget_on_the_primary_moves_to_the_fallback():
    answers = {
        PRIMARY: [http_error(503, BUSY)] * 3 + [OK] + [http_error(503, BUSY)] * 3 + [OK],
        FALLBACK: [OK],
    }
    cl, clk, seen = client(answers)
    cl("p", 10)  # 15 + 30 + 60 = 105 s
    assert cl.switch is None
    _, usage = cl("p", 10)  # 15 (120), 30 (150), 60 (210 >= 180): switch
    assert cl.switch and "half the wait budget" in cl.switch["reason"]
    assert usage["model"] == FALLBACK and cl.busy_waited == 210.0


def test_a_429_never_moves_to_the_fallback_model():
    cl, clk, seen = client({PRIMARY: [http_error(429, rate_body())], FALLBACK: [OK]})
    with pytest.raises(gemini.GeminiQuota):
        cl("p", 10)
    assert {m for m, _ in seen} == {PRIMARY} and cl.switch is None


def test_a_timeout_waits_like_a_503():
    def wrapped():
        return urllib.error.URLError(TimeoutError("timed out"))

    cl, clk, seen = client({PRIMARY: [TimeoutError("read timed out"), wrapped, OK]})
    _, usage = cl("p", 10)
    assert usage["model"] == PRIMARY and [s for s in clk.sleeps if s >= 15] == [15.0, 30.0]
    assert cl.stats()["timeouts"] == 2 and cl.stats()["errors"][-1]["timeout_s"] == 90
    assert "응답 시간 초과 (90초)" in LB.gemini_error_text(cl.stats()["errors"][-1])


def test_the_fallback_can_be_named_or_turned_off():
    assert gemini.fallback_model({}) == FALLBACK
    assert gemini.fallback_model({"GEMINI_FALLBACK_MODEL": "gemini-3.1-flash-lite"}) == (
        "gemini-3.1-flash-lite"
    )
    assert gemini.fallback_model({"GEMINI_FALLBACK_MODEL": "none"}) is None
    cl, _, _ = client({PRIMARY: [OK]}, env={**ENV, "GEMINI_FALLBACK_MODEL": "none"})
    assert cl.fallback is None


def test_the_run_time_cap_stops_further_requests():
    cl, clk, seen = client({PRIMARY: [OK]})
    cl("p", 10)
    clk.t += gemini.RUN_DEADLINE_S + 1
    with pytest.raises(gemini.GeminiUnavailable) as e:
        cl("p", 10)
    assert "run time cap" in str(e.value) and len(seen) == 1


def test_the_models_reach_the_run_log_and_the_live_log():
    c = {
        "rounds": [{"usage": {"model": PRIMARY}}, {"usage": {"model": FALLBACK}}],
        "gemini": {
            "primary_model": PRIMARY,
            "fallback_model": FALLBACK,
            "fallback_used": {"to": FALLBACK, "at_request": 5, "reason": "503: x"},
        },
    }
    assert LB.models_used(c) == [PRIMARY, FALLBACK]
    t = LB.models_text(c)
    assert "쓴 모델 gemini-3.6-flash, gemini-3.5-flash-lite" in t and "요청 5부터" in t
    log = LB._gemini_log(c)
    assert log["gemini_models"] == [PRIMARY, FALLBACK] and log["gemini_fallback"] == FALLBACK


# ----------------------------------------------------------------------------- follow-up
VALID = {
    "valid": True,
    "code": None,
    "rounds": [],
    "opinions": {"technical": "RSI는 낮은 구간입니다.", "quant": "기준 폭이 넓습니다."},
    "critique": None,
    "answer": None,
    "summary": "오늘은 변동성이 큰 상태이며 E밴드 하단을 되찾는지가 관전 포인트입니다.",
    "excluded": {},
    "role_valid": {"technical": True, "quant": True},
    "partial": False,
    "chars": 60,
    "calls": 3,
}
DOWN = {"valid": False, "code": "unavailable", "rounds": [], "reason": "Gemini 503"}


def with_run(monkeypatch, result):
    monkeypatch.setattr(LB.DB, "run", lambda *a, **k: dict(result))
    monkeypatch.setattr(LB.DB13, "run", lambda *a, **k: dict(result))  # live-v13 (record 37)


def lines(root):
    return livelog.entries(root / livelog.REL)


def test_a_503_day_is_pending_and_the_retry_sends_one_follow_up(root, cfg, monkeypatch):
    sent = []
    with_run(monkeypatch, DOWN)
    res = run(root, cfg, send=True, use_llm=True, post=ok_post(sent))
    assert res["status"] == "BRIEFED" and "없음 (LLM 호출 실패)" in sent[0]["text"]
    brief = [e for e in lines(root) if e["kind"] == "brief"][0]
    assert brief["commentary_pending"] is True
    with_run(monkeypatch, VALID)
    later = TB.NOW + pd.Timedelta(hours=2)
    fu = run(root, cfg, now=later, send=True, retry=True, use_llm=True, post=ok_post(sent))
    assert fu["status"] == "FOLLOWUP_SENT" and len(sent) == 2
    text = sent[1]["text"]
    assert text.startswith("[SOXL 브리핑 보충] 2026-11-06 · AI 토론")
    assert "- 기술: RSI는 낮은 구간입니다." in text and "요약: " in text
    assert "3일 내 큰 변동" not in text and "20일선:" not in text  # no quantitative part
    f = [e for e in lines(root) if e["kind"] == "commentary_followup"]
    assert len(f) == 1 and f[0]["sent"] and f[0]["valid"]
    # the backup schedule (retry mode) and a manual send do nothing more
    again = run(root, cfg, now=later, send=True, retry=True, use_llm=True, post=ok_post(sent))
    assert again["status"] == "ALREADY_BRIEFED" and again.get("followup") == "sent"
    manual = run(root, cfg, now=later, send=True, use_llm=True, post=ok_post(sent))
    assert manual["status"] == "ALREADY_BRIEFED" and len(sent) == 2
    rep = livelog.report(root / livelog.REL)["commentary_followup"]
    assert rep == {"pending_days": 1, "sent": 1, "attempts": 1}


def test_a_failed_follow_up_is_quiet_and_the_next_retry_may_try_again(root, cfg, monkeypatch):
    sent = []
    with_run(monkeypatch, DOWN)
    run(root, cfg, send=True, use_llm=True, post=ok_post(sent))
    later = TB.NOW + pd.Timedelta(hours=2)
    fu = run(root, cfg, now=later, send=True, retry=True, use_llm=True, post=ok_post(sent))
    assert fu["status"] == "FOLLOWUP_FAILED" and len(sent) == 1  # nothing sent
    f = [e for e in lines(root) if e["kind"] == "commentary_followup"]
    assert len(f) == 1 and not f[0]["sent"] and f[0]["code"] == "unavailable"
    with_run(monkeypatch, VALID)
    fu2 = run(root, cfg, now=later, send=True, retry=True, use_llm=True, post=ok_post(sent))
    assert fu2["status"] == "FOLLOWUP_SENT" and len(sent) == 2
    assert livelog.verify(root / livelog.REL) == len(lines(root))


def test_a_day_with_its_commentary_gets_no_follow_up(root, cfg, monkeypatch):
    sent = []
    with_run(monkeypatch, VALID)
    run(root, cfg, send=True, use_llm=True, post=ok_post(sent))
    brief = [e for e in lines(root) if e["kind"] == "brief"][0]
    assert brief["commentary_pending"] is False
    later = TB.NOW + pd.Timedelta(hours=2)
    r = run(root, cfg, now=later, send=True, retry=True, use_llm=True, post=ok_post(sent))
    assert r["status"] == "ALREADY_BRIEFED" and len(sent) == 1
    assert not [e for e in lines(root) if e["kind"] == "commentary_followup"]


@pytest.mark.parametrize("code", ["quota_rate", "quota_daily", "request_cap", "rejected"])
def test_only_an_unavailable_commentary_is_pending(root, cfg, monkeypatch, code):
    with_run(monkeypatch, {**DOWN, "code": code})
    run(root, cfg, send=True, use_llm=True, post=ok_post([]))
    assert [e for e in lines(root) if e["kind"] == "brief"][0]["commentary_pending"] is False


def test_the_follow_up_on_the_real_1112_input(b12, tmp_path):
    """The recorded 2026-11-12 LLM input, the v11 scripted replies: one follow-up message."""
    log, out = tmp_path / "live/log.jsonl", tmp_path / "live/briefs"
    out.mkdir(parents=True)
    (out / "2026-11-12.json").write_text(json.dumps(b12, ensure_ascii=False), encoding="utf-8")
    livelog.append(log, {"kind": "brief", "date": "2026-11-12", "commentary_pending": True})
    crit = V11.rounds(b12, "critic")[0]["parsed"]
    replies = {
        "critic": [crit],
        "answer": [
            "VIX 1년 순위까지 보면 그 지적을 받아들이며 이 상승 신호는 신뢰하기 어렵습니다."
        ],
        "summary": [V11.rounds(b12, "summary")[1]["parsed"]["opinion"]],
    }
    sent, said = [], []
    r = LB.followup(log, out, "2026-11-12", ENV, V11.scripted(b12, replies, []),
                    ok_post(sent), said.append)  # fmt: skip
    assert r["status"] == "FOLLOWUP_SENT" and len(sent) == 1
    assert sent[0]["text"].startswith("[SOXL 브리핑 보충] 2026-11-12 · AI 토론\n\n- 기술: ")
    assert (out / "2026-11-12.followup.json").exists() and any("해설 검증: 유효" in x for x in said)
    again = LB.followup(log, out, "2026-11-12", ENV, None, ok_post(sent), said.append)
    assert again["followup"] == "sent" and len(sent) == 1
