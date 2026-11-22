"""Commentary live-v9 (decision record 35): 과매도 / 과매수 as definitional terms (never beside
a prediction form), indicator names not in the input refused, a failed summary leaves out only
itself, the 12-request cap per run, 503 waits, and the summary / critique similarity record. Uses
the six replies of dry-run run 42946867570 (2026-11-10 close, live-v8, all passed) and, for the
morning runs whose reply texts are not in the logs, replies reconstructed from the logged reasons
(marked). Mock transport only: no real Gemini call."""

import json

import pytest
from conftest import ROOT

from soxl_alert.live import brief as LB
from soxl_alert.live import debate as DB
from soxl_alert.live import gemini, repetition

FIXTURE = ROOT / "tests/fixtures/live/gemini_2026-11-11_v8_dryrun.json"
ENV = {"GEMINI_API_KEY": "AIzaFAKEKEY1234567890"}
# live-v10: an answer brings an input item the critique did not (VIX here)
ANSWER_OK = "비판을 받아들이며 VIX 순위가 높은 고변동에서는 이 반등 신호를 보기 어렵습니다."
ALERT = {"as_of": "2026-11-10", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}


@pytest.fixture
def fx():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def facts(fx):
    return fx["llm_input"]


def errs(facts, text, kind="opinion", role="technical", target="기술"):
    data = {"stage": facts["stage"], "opinion": text}
    if kind == "critic":
        data["target"] = target
    return DB.check_reply(
        data, facts, DB.allowed_numbers(facts), kind, ("기술", "퀀트", "국면"), role=role
    )


# ----------------------------------------------------------------------------- definitional terms
@pytest.mark.parametrize(
    "text,kind,role",
    [
        ("RSI는 과매도 구간입니다.", "opinion", "technical"),
        ("스토캐스틱 %K는 과매도 영역에 있습니다.", "opinion", "technical"),
        ("RSI가 과매수 구간이 아닙니다.", "opinion", "technical"),
        ("과매도 구간이지만 하락 추세에서는 이 반등 신호를 보기 어렵습니다.", "critic", "critic"),
        (
            "오늘은 RSI가 과매도 구간입니다. E밴드 하단을 되찾는지가 관전 포인트입니다.",
            "summary",
            "summary",
        ),  # fmt: skip
    ],
)
def test_overbought_oversold_need_no_usual_form(facts, text, kind, role):
    assert errs(facts, text, kind, role) == []


@pytest.mark.parametrize(
    "text",
    [
        "RSI가 과매도 구간이라 곧 반등하겠습니다.",
        "과매도 구간이라 반등할 수 있습니다.",
        "과매수 구간이라 하락할 수 있습니다.",
        "과매도 구간이므로 회복할 것으로 봅니다.",
    ],
)
def test_a_definitional_term_beside_a_prediction_is_refused(facts, text):
    assert any("prediction" in e or "direction claim" in e for e in errs(facts, text)), errs(
        facts, text
    )


def test_signal_words_still_need_the_usual_form(facts):
    assert any("usual interpretation" in e for e in errs(facts, "RSI는 반등 구간입니다."))
    assert errs(facts, "RSI가 Signal 위에 있어 통상 반등 신호로 봅니다.") == []
    assert any("usual interpretation" in e for e in errs(facts, "상승 신호가 나왔습니다."))


# ----------------------------------------------------------------------------- indicator names
@pytest.mark.parametrize("name", ["골든크로스", "데드 크로스", "MACD", "macd", "볼린저 밴드"])
def test_an_indicator_name_not_in_the_input_is_refused(facts, name):
    text = f"{name} 해석은 통상 반등 신호로 봅니다."
    assert any("not in the input" in e and "indicator" in e for e in errs(facts, text))


def test_the_stochastic_cross_in_input_terms_passes(facts):
    assert errs(facts, "%K의 %D 상향 교차는 통상 단기 반등 신호로 해석합니다.") == []


def test_an_indicator_name_the_input_carries_is_allowed(facts):
    f = dict(facts, technical=[*facts["technical"], {"name": "MACD", "value": 1.2}])
    assert not any("indicator" in e for e in errs(f, "MACD는 통상 반등 신호로 봅니다."))


def test_the_prompt_tells_the_cross_wording_and_the_definitional_terms(facts):
    p = DB.prompt("opinion", "technical", json.dumps(facts, ensure_ascii=False))
    assert "'%K의 %D 상향 교차'" in p and "골든크로스" in p
    assert "과매수·과매도는 RSI·스토캐스틱 상태의 이름으로 그대로 쓸 수 있다" in p
    s = DB.prompt("summary", "summary", json.dumps(facts, ensure_ascii=False))
    assert "비판·답변 문장을 그대로 옮기지 말고 한 문장으로 종합한다" in s
    assert DB.PROMPT_VERSION in ("live-v9", "live-v10", "live-v11", "live-v12")


# ----------------------------------------------------------------------------- run 42946867570
def test_the_1111_replies_under_v9(facts, fx):
    r = fx["replies"]
    assert sum(len(v if isinstance(v, str) else v["opinion"]) for v in r.values()) == 521
    assert errs(facts, r["technical"]) == []
    assert errs(facts, r["quant"], role="quant") == []
    assert errs(facts, r["regime"], role="regime") == []
    c = r["critic"]
    assert errs(facts, c["opinion"], "critic", "critic", c["target"]) == []
    assert errs(facts, r["summary"], "summary", "summary") == []
    # the answer named 골든크로스, which the input does not carry: refused under v9
    e = errs(facts, r["answer"], "answer", "technical")
    assert len(e) == 1 and "골든크로스" in e[0]


def scripted(replies):
    """A generate function answering by role and kind; each value is a list of replies in turn
    (the last repeats), a reply being text or a dict."""
    seen = {}

    def gen(p, n, env=None):
        if "역할: 요약자" in p:
            key = "summary"
        elif "역할: 비판자" in p:
            key = "critic"
        elif "위 비판은 너의 의견에 대한 것이다" in p:
            key = "answer"
        else:
            key = next(r for r, t in DB.TITLES.items() if f"역할: {t}" in p)
        i = seen.get(key, 0)
        seen[key] = i + 1
        seq = replies[key]
        rep = seq[min(i, len(seq) - 1)]
        d = rep if isinstance(rep, dict) else {"opinion": rep}
        d = {"stage": "정상", **d}
        return json.dumps(d, ensure_ascii=False), {"finish_reason": "STOP"}

    gen.seen = seen
    return gen


def v8_replies(fx):
    r = fx["replies"]
    return {
        "technical": [r["technical"]],
        "quant": [r["quant"]],
        "regime": [r["regime"]],
        "critic": [r["critic"]],
        "answer": [r["answer"]],
        "summary": [r["summary"]],
    }


def test_the_1111_run_under_v9_keeps_everything_but_the_answer(facts, fx):
    c = DB.run(facts, env=ENV, generate=scripted(v8_replies(fx)))
    assert c["valid"] and c["partial"] and c["answer"] is None
    assert c["excluded"]["answer"]["code"] == "rejected" and c["summary"]
    msg = LB.message(ALERT, {}, None, c)
    assert "- 답변(기술): 제외 (규칙 위반)" in msg and msg.splitlines()[-1].startswith("요약: 오늘")
    assert c["summary_critique_similarity"] == round(
        repetition.jaccard(c["summary"], c["critique"]["text"]), 3
    )


# ----------------------------------------------------------------------------- morning reasons
# The reply texts of runs 42941520722 and 42943562685 are not in the logs (only the reasons
# are); these are reconstructions that trigger the logged reasons.
MORNING_OVERSOLD = "오늘은 RSI가 과매도 구간입니다. E밴드 하단을 되찾는지가 관전 포인트입니다."
MORNING_PARAPHRASE = "20일선 산술상 가격이 그대로면 반등 없이 하락 중입니다."
MORNING_NO_WATCH = "오늘은 고변동 하락 추세 국면에서 지표가 낮은 구간에 있습니다."


def test_the_oversold_summary_now_passes(facts, fx):
    reps = v8_replies(fx) | {"answer": [fx["replies"]["critic"]["opinion"]]}
    reps["answer"] = [ANSWER_OK]
    reps["summary"] = [MORNING_OVERSOLD]
    c = DB.run(facts, env=ENV, generate=scripted(reps))
    assert c["valid"] and not c["partial"] and c["summary"] == MORNING_OVERSOLD


def test_a_paraphrasing_technical_opinion_is_left_out_and_the_rest_shown(facts, fx):
    reps = v8_replies(fx)
    reps["technical"] = [MORNING_PARAPHRASE]
    reps["critic"] = [{"target": "퀀트", "opinion": "고변동 하락 추세에서는 큰 기준 폭의 해석이 "
                       "제한적일 수 있습니다."}]  # fmt: skip
    reps["answer"] = ["VIX 순위까지 보면 이 신호 해석이 제한적이라는 점을 받아들입니다."]
    g = scripted(reps)
    c = DB.run(facts, env=ENV, generate=g)
    assert c["valid"] and c["partial"] and "technical" not in c["opinions"]
    assert g.seen["technical"] == 2  # asked once more, with the violation stated
    # live-v11: '반등' is no longer a paraphrase word; the changed phrase still refuses it
    assert "20-day line phrase changed" in c["excluded"]["technical"]["reason"]
    msg = LB.message(ALERT, {}, None, c)
    assert "- 기술: 제외 (규칙 위반)" in msg and "- 퀀트: " in msg and "요약: " in msg


def test_a_summary_without_a_watch_point_is_left_out_alone(facts, fx):
    reps = v8_replies(fx)
    reps["answer"] = [ANSWER_OK]
    reps["summary"] = [MORNING_NO_WATCH]
    c = DB.run(facts, env=ENV, generate=scripted(reps))
    assert c["valid"] and c["partial"] and c["summary"] is None
    assert "watch point" in c["excluded"]["summary"]["reason"]
    assert c["critique"] and c["answer"] and len(c["opinions"]) == 3
    assert c["summary_critique_similarity"] is None
    lines = LB.message(ALERT, {}, None, c).splitlines()
    assert lines[-1] == "요약: 제외 (규칙 위반)" and any(
        x.startswith("- 답변(기술): ") for x in lines
    )


def test_a_failed_critique_skips_the_answer_and_keeps_the_summary(facts, fx):
    reps = v8_replies(fx)
    reps["critic"] = [{"target": "기술", "opinion": "기술 의견은 반등을 말했습니다."}]
    c = DB.run(facts, env=ENV, generate=scripted(reps))
    assert c["valid"] and c["critique"] is None and c["answer"] is None and c["summary"]
    assert "- 비판: 제외 (규칙 위반)" in LB.message(ALERT, {}, None, c)


# ----------------------------------------------------------------------------- request cap
class Clock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def doc(d):
    text = json.dumps({"stage": "정상", **d}, ensure_ascii=False)
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}


def test_the_12_request_cap_ends_with_what_passed(facts, fx):
    """A timeout (2 requests for one call), then every round's first ask violates and its second
    passes: the summary's second ask would be the 13th request, so it is not sent."""
    r = fx["replies"]
    good = {
        "technical": {"opinion": r["technical"]},
        "quant": {"opinion": r["quant"]},
        "regime": {"opinion": r["regime"]},
        "critic": r["critic"],
        "answer": {"opinion": ANSWER_OK},
        "summary": {"opinion": r["summary"]},
    }
    bad = {"opinion": "오늘 단계는 NORMAL입니다."}
    order = ["technical", "quant", "regime", "critic", "answer", "summary"]
    answers = [TimeoutError("timed out")]
    for k in order:
        answers += [bad, good[k]]
    sent = []

    def post(url, body, headers, timeout):
        a = answers[len(sent)]
        sent.append(a)
        if isinstance(a, BaseException):
            raise a
        return json.dumps(doc(a)).encode()

    clk = Clock()
    client = gemini.Client(ENV, post, clk.sleep, clk.now)
    c = DB.run(facts, env=ENV, generate=client)
    assert len(sent) == gemini.REQUEST_CAP == 12 and c["gemini"]["requests"] == 12
    assert c["valid"] and c["partial"] and c["summary"] is None
    assert c["excluded"]["summary"]["code"] == "capped"
    assert c["critique"] and c["answer"] and len(c["opinions"]) == 3
    assert LB.message(ALERT, {}, None, c).splitlines()[-1] == "요약: 제외 (요청 상한)"


def test_the_cap_with_fewer_than_two_opinions_gives_no_commentary(facts, fx, monkeypatch):
    monkeypatch.setattr(gemini, "REQUEST_CAP", 1)
    g = scripted(v8_replies(fx))
    c = DB.run(facts, env=ENV, generate=g)
    assert not c["valid"] and c["code"] == "request_cap" and sum(g.seen.values()) == 1
    assert "없음 (Gemini 요청 상한)" in LB.message(ALERT, {}, None, c)


def test_the_cap_after_two_opinions_keeps_them(facts, fx, monkeypatch):
    monkeypatch.setattr(gemini, "REQUEST_CAP", 2)
    c = DB.run(facts, env=ENV, generate=scripted(v8_replies(fx)))
    assert c["valid"] and set(c["opinions"]) == {"technical", "quant"}
    assert {k: v["code"] for k, v in c["excluded"].items()} == dict.fromkeys(
        ("regime", "critic", "answer", "summary"), "capped"
    )
    msg = LB.message(ALERT, {}, None, c)
    assert "- 국면: 제외 (요청 상한)" in msg and "- 비판: 제외 (요청 상한)" in msg
    assert msg.splitlines()[-1] == "요약: 제외 (요청 상한)"


def test_the_client_never_sends_past_its_cap():
    clk = Clock()
    ok = doc({"opinion": "x"})
    client = gemini.Client(ENV, lambda *a: json.dumps(ok).encode(), clk.sleep, clk.now, 3)
    for _ in range(3):
        client("p", 10)
    with pytest.raises(gemini.GeminiBudget):
        client("p", 10)
    assert client.requests == 3


# ----------------------------------------------------------------------------- 503
def http_503(delay=None):
    import io
    import urllib.error

    err = {"code": 503, "message": "This model is currently experiencing high demand.",
           "status": "UNAVAILABLE"}  # fmt: skip
    if delay:
        err["details"] = [{"@type": gemini.RETRY_TYPE, "retryDelay": delay}]
    raw = json.dumps({"error": err}).encode()
    return urllib.error.HTTPError(gemini.ENDPOINT, 503, "Service Unavailable", {}, io.BytesIO(raw))


def client_of(answers):
    clk = Clock()
    queue = list(answers)

    def post(url, body, headers, timeout):
        a = queue.pop(0)
        a = a() if callable(a) else a
        if isinstance(a, BaseException):
            raise a
        return json.dumps(a).encode()

    return gemini.Client(ENV, post, clk.sleep, clk.now), clk


def test_a_503_waits_10_seconds_then_succeeds():
    cl, clk = client_of([http_503, doc({"opinion": "x"})])
    cl("p", 10)
    assert clk.sleeps == [15.0] and cl.waited == 15.0 and cl.requests == 2  # 15 s (record 36)


def test_a_503_with_retry_delay_waits_that_long_capped_at_90():
    cl, clk = client_of([lambda: http_503("7s"), doc({"opinion": "x"})])
    cl("p", 10)
    assert clk.sleeps == [7.0]
    cl2, clk2 = client_of([lambda: http_503("500s"), doc({"opinion": "x"})])
    cl2("p", 10)
    assert clk2.sleeps == [90.0]


def test_503_waits_share_the_360_second_budget():
    cl, clk = client_of([http_503, doc({"opinion": "x"})])
    cl.fallback = None  # the primary-only path (record 36 would move to the fallback here)
    cl.waited = 355.0  # what earlier 429 / 503 waits of this run already used
    with pytest.raises(gemini.GeminiUnavailable) as e:
        cl("p", 10)
    assert "budget" in str(e.value) and clk.sleeps == [] and cl.requests == 1


def test_a_503_failure_reads_as_a_call_failure(facts, fx):
    cl, _ = client_of([http_503] * 3)
    c = DB.run(facts, env=ENV, generate=cl)
    assert not c["valid"] and c["code"] == "unavailable"
    assert "없음 (LLM 호출 실패)" in LB.message(ALERT, {}, None, c)
