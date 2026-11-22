"""Commentary live-v6 (decision record 33): the 'usual interpretation' form is allowed, prediction,
probability, target price, trade advice and arithmetic paraphrase stay refused, at most two numbers
per reply, a critique needs a reason, a summary needs a conditional watch point, the dynamic length
budget, and the 2026-11-10 numbers-only commentary under the new rules. No network."""

import copy
import json
from pathlib import Path

import pytest
from conftest import ROOT

from soxl_alert.live import brief as LB
from soxl_alert.live import debate as DB
from soxl_alert.live import quant

FIXTURE = ROOT / "tests/fixtures/live/gemini_2026-11-10_numbers_commentary.json"
ARITH = {
    "name": "20일선 산술",
    "direction": "하락 중",
    "flip_days": 3,
    "phrase": "가격이 그대로면 3일 뒤 상승 전환",
}


@pytest.fixture
def fx():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def facts(fx):
    f = copy.deepcopy(fx["llm_input"])
    f["technical"].append(dict(ARITH))
    return f


def errs(facts, text, kind="opinion", targets=("기술", "퀀트", "국면"), limit=None):
    data = {"stage": facts["stage"], "opinion": text}
    if kind == "critic":
        data["target"] = "기술"
    return DB.check_reply(data, facts, DB.allowed_numbers(facts), kind, targets, limit)


# ----------------------------------------------------------------------------- usual interpretation
@pytest.mark.parametrize(
    "text",
    [
        "RSI 30 부근은 통상 과매도 구간으로 본다.",
        "%K의 %D 상향 교차는 통상 단기 반등 신호로 해석한다.",
        "E밴드 하단 아래 종가는 통상 과매도로 여겨진다.",
        "RSI가 Signal 위에 있는 것은 통상 반등 신호로 해석됩니다.",
    ],
)
def test_the_usual_form_passes(facts, text):
    assert errs(facts, text) == []


@pytest.mark.parametrize(
    "text,why",
    [
        # live-v9 (decision record 35): 과매도 as a definitional term passes without 통상; the
        # same test now uses a signal word, which still needs the usual form
        ("RSI 30 부근은 반등 구간이다.", "usual interpretation"),
        ("RSI 30 부근은 반등 신호로 본다.", "usual interpretation"),  # the form without 통상
        ("스토캐스틱 교차는 반등 신호다.", "usual interpretation"),
        ("통상 과매도지만 곧 반등한다.", "usual interpretation"),
        ("RSI가 낮아 반등할 것이다.", "direction claim"),
        ("통상 과매도로 보며 반등 가능성이 높다.", "prediction"),
        ("하락 추세가 이어질 것으로 예상된다.", "prediction"),
    ],
)
def test_assertions_and_predictions_are_refused(facts, text, why):
    assert any(why in e for e in errs(facts, text)), errs(facts, text)


@pytest.mark.parametrize(
    "text",
    [
        "통상 과매도로 보며 반등 확률이 크다.",
        "통상 과매도로 보며 목표가는 70달러다.",
        "통상 과매도로 보므로 매수를 권한다.",
        "지금 진입은 이르다.",
    ],
)
def test_probability_target_and_advice_are_refused(facts, text):
    assert any("prediction" in e or "advice" in e for e in errs(facts, text)), errs(facts, text)


# ----------------------------------------------------------------------------- 20-day line
def test_the_arithmetic_may_be_quoted_verbatim_only(facts):
    # addendum 3 (live-v8): the phrase is quoted in single quotes
    ok = "20일선은 하락 중이며 '가격이 그대로면 3일 뒤 상승 전환'이라는 산술이다."
    assert errs(facts, ok) == []
    for bad in (
        "20일선이 곧 오른다.",
        "3일 뒤 20일선이 상승 전환한다.",
        "20일선 산술상 가격이 그대로면 4일 뒤 상승 전환이다.",
    ):
        assert any("arithmetic" in e or "not in the input" in e for e in errs(facts, bad)), bad


def test_numbers_inside_the_quoted_phrase_are_not_counted(facts):
    text = "종가 56.06은 E밴드 하단 70.64 아래다. '가격이 그대로면 3일 뒤 상승 전환'이다."
    assert errs(facts, text) == []
    three = "종가 56.06은 E밴드 하단 70.64 아래이고 RSI는 32.93이다."
    assert any("numbers" in e for e in errs(facts, three))


# ----------------------------------------------------------------------------- critique, summary
def test_a_numbers_only_critique_is_refused_and_a_reasoned_one_passes(facts, fx):
    crit = next(r["parsed"]["opinion"] for r in fx["replies"] if r["kind"] == "critic")
    e = errs(facts, crit, "critic")
    assert any("reason" in x for x in e) and any("numbers" in x for x in e)
    assert any(
        "reason" in x for x in errs(facts, "경보 단계가 정상인데 기준 폭이 56%다.", "critic")
    )
    good = "고변동 하락 추세에서는 통상의 과매도 해석이 약할 수 있다."
    assert errs(facts, good, "critic") == []


def test_a_summary_needs_a_conditional_watch_point(facts):
    good = "오늘은 E밴드 아래의 고변동 상태다. E밴드 하단을 되찾는지가 관전 포인트다."
    assert errs(facts, good, "summary") == []
    bad = "오늘은 E밴드 아래의 고변동 상태다. 지표는 낮은 구간에 있다."
    assert any("watch point" in x for x in errs(facts, bad, "summary"))


# ----------------------------------------------------------------------------- 2026-11-10 replies
def test_the_1110_numbers_only_replies_are_refused_for_the_reasons_seen(facts, fx):
    by = {(r["role"], r["kind"]): r["parsed"]["opinion"] for r in fx["replies"]}
    expect = {
        ("technical", "opinion"): ["numbers"],
        ("quant", "opinion"): ["numbers"],
        ("regime", "opinion"): ["numbers"],
        ("critic", "critic"): ["numbers", "reason"],
        ("quant", "answer"): ["numbers"],
        ("summary", "summary"): ["numbers", "watch point"],
    }
    for key, reasons in expect.items():
        role, kind = key
        e = errs(facts, by[key], kind)
        for why in reasons:
            assert any(why in x for x in e), (key, e)
    # under live-v5 all six had passed (the replies were recorded as valid)
    assert fx["prompt_version"] == "live-v5"


# ----------------------------------------------------------------------------- length budget
def test_the_round_limit_keeps_the_whole_commentary_within_600():
    assert DB.round_limit("opinion", 0, 5) == 120
    assert DB.round_limit("critic", 360, 2) == 80  # three 120-character opinions
    assert DB.round_limit("critic", 180, 2) == 120  # short opinions leave room
    assert DB.round_limit("summary", 480, 0) == 120
    assert DB.round_limit("summary", 560, 0) == 40


def test_run_uses_the_budget_and_the_v6_prompt(facts):
    prompts = []
    texts = {
        "opinion": "E밴드 하단 아래 종가는 통상 과매도로 본다.",
        "critic": "고변동 하락 추세와 큰 기준 폭의 맥락에서는 통상의 과매도 해석이 쉽게 맞지 "
        "않을 수 있어 그 해석은 이 정도에서 약할 수 있다는 점을 봐야 한다.",
        "answer": "맞다, VIX 순위까지 보면 그 해석의 힘이 약해진다는 점을 받아들인다.",
        "summary": "오늘은 E밴드 아래의 고변동 상태다. E밴드 하단을 되찾는지가 관전 포인트다.",
    }

    def gen(p, n, env=None):
        prompts.append(p)
        kind = (
            "summary"
            if "역할: 요약자" in p
            else "critic"
            if "역할: 비판자" in p
            else "answer"
            if "위 비판은 너의 의견에 대한 것이다" in p
            else "opinion"
        )
        text = texts[kind]
        if kind == "opinion" and "역할: 국면 분석가" in p:  # live-v7: market context
            text = "고변동 하락 추세 국면이고 VIX 1년 순위가 높은 편이라 불안한 시장으로 봅니다."
        d = {"stage": facts["stage"], "opinion": text}
        if kind == "critic":
            d["target"] = "기술"
        return json.dumps(d, ensure_ascii=False), {"finish_reason": "STOP"}

    c = DB.run(facts, generate=gen)
    assert c["valid"] and c["calls"] == 6, c.get("reason")
    assert len(texts["critic"]) > 80 and c["critique"]["text"] == texts["critic"]
    assert c["chars"] <= DB.MAX_TOTAL_CHARS == 600
    p = prompts[0]
    assert "통상" in p and "20일선 산술은 가격이 변하지 않는다는 가정의 계산이다" in p
    assert "숫자의 의미를 말한다" in p
    assert (
        DB.PROMPT_VERSION
        in ("live-v6", "live-v7", "live-v8", "live-v9", "live-v10", "live-v11", "live-v12")
        and DB.MAX_CALLS == 24
    )


# ----------------------------------------------------------------------------- display
def test_title_and_fixed_note():
    alert = {"as_of": "2026-11-10", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    msg = LB.message(alert, {}, None, {"valid": False, "code": "disabled"})
    assert "AI 토론 (통상 해석, 검증된 예측 아님)" in msg.splitlines()
    note = (
        "이 프로젝트 백테스트(Phase 5, S2~S4)에서 보조지표의 방향 해석은 예측력이 확인되지 않았다."
    )
    assert note in quant.FIXED_NOTES


def test_fixture_is_the_recorded_brief():
    fx = json.loads(Path(FIXTURE).read_text(encoding="utf-8"))
    assert len(fx["replies"]) == 6 and fx["message"].startswith("[SOXL 브리핑] 2026-11-10")
