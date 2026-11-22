"""Commentary live-v7 (decision record 33 addendum 2): a critique or answer may name an
interpretation that appears in the opinion it addresses, with an evaluative word; predictions stay
refused; polite forms pass; the 20-day line phrase belongs to the technical role only; the regime
opinion rests on market context, not indicators. Uses the 2026-11-10 live-v6 dry-run replies."""

import json

import pytest
from conftest import ROOT

from soxl_alert.live import debate as DB

FIXTURE = ROOT / "tests/fixtures/live/gemini_2026-11-10_v6_dryrun.json"


@pytest.fixture
def fx():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def facts(fx):
    return fx["llm_input"]


def errs(facts, text, kind="opinion", role="technical", opinions=None, target="기술"):
    data = {"stage": facts["stage"], "opinion": text}
    if kind == "critic":
        data["target"] = target
    return DB.check_reply(
        data,
        facts,
        DB.allowed_numbers(facts),
        kind,
        ("기술", "퀀트", "국면"),
        role=role,
        opinions=opinions,
    )


def ops(fx):
    r = fx["replies"]
    return {"기술": r["technical"], "퀀트": r["quant"], "국면": r["regime"]}


# ----------------------------------------------------------------------------- critique / answer
def test_the_1110_critique_now_passes(facts, fx):
    c = fx["critic"]["reconstructed"]
    assert fx["critic"]["reply_in_log"] is False  # reconstruction, see the fixture's note
    e = errs(facts, c["opinion"], "critic", "critic", ops(fx), c["target"])
    assert e == []
    # live-v8 (addendum 3): the frame no longer needs the addressed opinion; it passes either way
    assert errs(facts, c["opinion"], "critic", "critic") == []


def test_the_addressed_opinion_condition_was_replaced_by_the_frame(facts, fx):
    """Addendum 2 required the word to be in the addressed opinion; addendum 3 (live-v8) replaced
    that with the sentence frame (신호/해석 + a fixed evaluative phrase)."""
    o = ops(fx)
    # 과매수 is not in the technical opinion: refused under v7, a framed sentence under v8
    framed = "고변동에서는 과매수 신호라는 해석이 약할 수 있습니다."
    assert errs(facts, framed, "critic", "critic", o) == []
    # no signal / interpretation and no evaluative phrase: refused under both
    plain = "기술 의견은 반등을 말했습니다."
    assert any("usual interpretation" in x for x in errs(facts, plain, "critic", "critic", o))
    # the target no longer matters
    other = "스토캐스틱의 과매도 해석은 약할 수 있습니다."
    assert errs(facts, other, "critic", "critic", o, "기술") == []
    assert errs(facts, other, "critic", "critic", o, "국면") == []


def test_an_answer_may_name_its_own_interpretation(facts, fx):
    o = ops(fx)
    ok = "반등 신호라는 해석은 고변동에서 제한적이라는 점을 받아들입니다."
    assert errs(facts, ok, "answer", "technical", o) == []
    assert errs(facts, ok, "answer", "quant", o) == []  # live-v8: the frame, whoever answers


@pytest.mark.parametrize(
    "text",
    [
        "고변동 하락 추세에서는 반등할 것이라는 해석이 약할 수 있습니다.",
        "반등 신호라는 해석과 달리 하락할 가능성이 높습니다.",
        "반등 신호로 보더라도 확률은 낮습니다.",
        "반등 신호라는 해석보다 목표가를 보는 편이 낫습니다.",
    ],
)
def test_predictions_stay_refused_in_a_critique(facts, fx, text):
    e = errs(facts, text, "critic", "critic", ops(fx))
    assert any("direction claim" in x or "prediction" in x for x in e), e


# ----------------------------------------------------------------------------- polite forms
@pytest.mark.parametrize(
    "text",
    [
        "RSI가 Signal 위에 있어 통상 반등 신호로 봅니다.",
        "E밴드 하단 아래 종가는 통상 과매도로 해석합니다.",
        "스토캐스틱이 낮은 것은 통상 과매도 구간으로 여겨집니다.",
        "RSI 30 부근은 통상 과매도로 해석됩니다.",
    ],
)
def test_polite_usual_forms_pass(facts, text):
    assert errs(facts, text) == []


# ----------------------------------------------------------------------------- 20-day line phrase
def test_the_phrase_belongs_to_the_technical_role(facts, fx):
    r = fx["replies"]
    # live-v8 (addendum 3): the technical opinion must also quote it in single quotes
    assert any("single quotes" in x for x in errs(facts, r["technical"]))
    quoted = r["technical"].replace(
        "가격이 그대로면 10일 안 전환 없음", "'가격이 그대로면 10일 안 전환 없음'"
    )
    assert errs(facts, quoted) == []
    for role, kind in (("regime", "opinion"), ("quant", "opinion"), ("summary", "summary")):
        text = (
            "고변동 하락 추세 국면이고 VIX 1년 순위가 높은 편입니다. 가격이 그대로면 10일 안 전환 "
            "없음이라는 산술입니다."
            if role != "summary"
            else "오늘은 고변동 상태입니다. 가격이 그대로면 10일 안 전환 없음이며 E밴드 하단을 "
            "되찾는지 봅니다."
        )
        assert any("phrase" in x for x in errs(facts, text, kind, role)), role


def test_a_summary_may_name_the_line_only_as_a_watch_point(facts):
    ok = "오늘은 고변동 상태입니다. 20일선 기울기가 바뀌는지가 관전 포인트입니다."
    assert errs(facts, ok, "summary", "summary") == []
    # live-v11 (decision record 35 addendum 3): the line's present direction is allowed in every
    # role; saying when it turns is still refused
    now = "오늘은 고변동 상태입니다. 20일선은 하락 중이며 E밴드 하단을 되찾는지 봅니다."
    assert errs(facts, now, "summary", "summary") == []
    bad = "오늘은 고변동 상태입니다. 20일선은 곧 전환되며 E밴드 하단을 되찾는지 봅니다."
    assert any("20-day line" in x for x in errs(facts, bad, "summary", "summary"))


# ----------------------------------------------------------------------------- regime focus
def test_the_regime_opinion_rests_on_market_context(facts):
    ok = "고변동 하락 추세 국면에서 VIX 1년 순위가 높은 편이라 시장 불안이 큰 상태로 봅니다."
    assert errs(facts, ok, "opinion", "regime") == []
    spy = "SOXX가 200일선 아래이고 VIX가 높은 편이라 반도체 쪽 약세가 두드러진 상태입니다."
    # live-v11 (decision record 35 addendum 3): 약세 in a present-state sentence passes
    assert errs(facts, spy, "opinion", "regime") == []
    spy_usual = "SOXX가 200일선 아래이고 VIX가 높아 반도체 쪽 약세로 이어질 수 있습니다."
    assert any("prediction" in x for x in errs(facts, spy_usual, "opinion", "regime"))
    one = "고변동 하락 추세 국면이라 흔들림이 큰 상태입니다."
    assert any("regime opinion" in x for x in errs(facts, one, "opinion", "regime"))
    tech = "고변동 하락 추세 국면이고 VIX도 높으며 스토캐스틱은 통상 과매도로 봅니다."
    assert any("technical indicator" in x for x in errs(facts, tech, "opinion", "regime"))
    # the same indicator talk is fine in the technical role
    assert errs(facts, "스토캐스틱이 낮아 통상 과매도로 봅니다.", "opinion", "technical") == []


def test_the_1110_v6_replies_under_v7(facts, fx):
    r = fx["replies"]
    assert all("single quotes" in x for x in errs(facts, r["technical"]))  # v8: quoting only
    assert errs(facts, r["quant"], "opinion", "quant") == []
    reg = errs(facts, r["regime"], "opinion", "regime")
    assert any("technical indicator" in x for x in reg) and any("phrase" in x for x in reg)
    summ = errs(facts, r["summary"], "summary", "summary")
    assert any("phrase" in x for x in summ)


# ----------------------------------------------------------------------------- prompt
def test_v7_prompt_and_rules(facts):
    p = DB.prompt("opinion", "regime", json.dumps(facts, ensure_ascii=False))
    assert "~습니다/~입니다 체" in p and "기술 역할만" in p
    assert "200일선" in p and "VIX" in p
    assert (
        DB.PROMPT_VERSION in ("live-v7", "live-v8", "live-v9", "live-v10", "live-v11", "live-v12")
        and DB.MAX_CALLS == 24
    )
