"""Commentary live-v8 (decision record 33 addendum 3): critique / answer direction words only in a
sentence judging a signal or interpretation with a fixed evaluative phrase; the 20-day line phrase
quoted in single quotes and matched exactly; trade-advice terms with indicator exceptions. Uses the
2026-11-10 live-v7 dry-run replies."""

import json

import pytest
from conftest import ROOT

from soxl_alert.live import debate as DB

FIXTURE = ROOT / "tests/fixtures/live/gemini_2026-11-10_v7_dryrun.json"
PHRASE = "가격이 그대로면 10일 안 전환 없음"


@pytest.fixture
def fx():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def facts(fx):
    return fx["llm_input"]


def errs(facts, text, kind="opinion", role="technical"):
    data = {"stage": facts["stage"], "opinion": text}
    if kind == "critic":
        data["target"] = "기술"
    return DB.check_reply(
        data, facts, DB.allowed_numbers(facts), kind, ("기술", "퀀트", "국면"), role=role
    )


def critic(facts, text):
    return errs(facts, text, "critic", "critic")


# ----------------------------------------------------------------------------- critique frame
PASS_EXAMPLES = [
    "하락 추세와 높은 변동성에서는 과매도 해석을 반등 신호로 보기 어렵습니다.",
    "SOXX가 200일선 아래에 있어 이 반등 신호는 신뢰도가 낮을 수 있습니다.",
]


@pytest.mark.parametrize("text", PASS_EXAMPLES)
def test_the_two_frame_examples_pass_in_a_critique_and_an_answer(facts, text):
    assert critic(facts, text) == []
    assert errs(facts, text, "answer", "technical") == []


def test_the_1110_v7_critique_passes_now(facts, fx):
    c = fx["critic"]
    assert c["reply_in_log"] is False  # reconstruction, see the fixture's note
    assert "반등" not in fx["replies"]["technical"]  # the word the v7 rule required to be there
    assert critic(facts, c["reconstructed"]["opinion"]) == []


@pytest.mark.parametrize(
    "text,why",
    [
        ("과매도 상태라 반등할 것입니다.", "direction claim"),
        ("고변동이지만 반등이 나올 수 있습니다.", "signal or interpretation"),
        ("반등 신호가 나올 수 있습니다.", "signal or interpretation"),  # no evaluative phrase
        ("하락 추세에서는 반등을 보기 어렵습니다.", "signal or interpretation"),  # no 신호/해석
        ("과매도 해석은 반등 신호로 보기 어렵고 확률도 낮습니다.", "prediction"),
        ("반등 신호로 보기 어려우니 비중을 줄이는 대응이 낫습니다.", "trade advice"),
        ("반등 신호는 신뢰도가 낮고 목표가도 멀어 보입니다.", "prediction"),
    ],
)
def test_predictions_and_bare_direction_words_stay_refused(facts, text, why):
    e = critic(facts, text)
    assert any(why in x for x in e), e


def test_up_and_down_are_direction_words_in_a_critique(facts):
    e = critic(facts, "고변동이라는 맥락에서는 상승이 나올 수 있습니다.")
    assert any("signal or interpretation" in x for x in e), e
    assert critic(facts, "고변동이라는 맥락에서는 이 상승 신호를 신뢰하기 어렵습니다.") == []


def test_regime_names_are_not_direction_words(facts):
    ok = "하락 추세와 높은 변동성이라는 맥락을 함께 봐야 합니다."
    assert critic(facts, ok) == []


def test_opinions_keep_the_usual_form_only(facts):
    # the frame is for critiques and answers; an opinion still needs '통상 ~로 봅니다'
    assert any("usual interpretation" in x for x in errs(facts, PASS_EXAMPLES[0]))


# ----------------------------------------------------------------------------- phrase quotes
def test_the_phrase_is_quoted_exactly(facts):
    assert errs(facts, f"20일선 산술은 '{PHRASE}'입니다.") == []
    assert errs(facts, f"20일선 산술은 ‘{PHRASE}’입니다.") == []  # typographic quotes
    for bad in (
        "20일선 산술은 '가격이 그대로면 10일 안 전환 없습니다'입니다.",  # altered inside quotes
        f"20일선 산술은 {PHRASE}입니다.",  # not quoted
        "가격이 그대로면 10일 안 전환 없습니다.",  # the 2026-11-10 v7 sentence
    ):
        assert any("phrase" in x for x in errs(facts, bad)), bad


def test_an_altered_quote_is_named_as_such(facts):
    e = errs(facts, "종가가 낮습니다. '가격이 그대로면 10일 안 전환 없습니다'.")
    assert any("differs from the input phrase" in x for x in e), e


def test_the_1110_v7_technical_sentence_is_now_refused(facts, fx):
    e = errs(facts, fx["replies"]["technical"])
    assert any("phrase" in x for x in e), e


def test_other_roles_still_may_not_quote(facts):
    text = f"고변동 하락 추세 국면이고 VIX가 높으며 20일선 산술은 '{PHRASE}'입니다."
    assert any("phrase" in x for x in errs(facts, text, "opinion", "regime"))


# ----------------------------------------------------------------------------- advice terms
@pytest.mark.parametrize(
    "text",
    [
        "고변동 하락 추세 국면이고 SOXX가 200일선 아래라 위험 관리가 중요합니다.",
        "고변동 하락 추세 국면이고 VIX가 높아 신중한 전략이 필요합니다.",
        "고변동 하락 추세 국면이고 VIX가 높아 청산을 고려할 때입니다.",
        "고변동 하락 추세 국면이고 VIX가 높아 매수는 이릅니다.",
    ],
)
def test_advice_terms_are_refused(facts, text):
    assert any("trade advice" in x for x in errs(facts, text, "opinion", "regime"))


def test_the_1110_v7_regime_reply_is_refused_for_advice(facts, fx):
    e = errs(facts, fx["replies"]["regime"], "opinion", "regime")
    assert any("trade advice" in x for x in e), e


@pytest.mark.parametrize(
    "text",
    [
        "스토캐스틱이 낮아 매수·매도 압력 가운데 매도 압력이 우세한 상태로 봅니다.",
        "종가가 E밴드 하단 아래라 통상 매도세가 강한 상태로 해석합니다.",
    ],
)
def test_indicator_phrases_with_buy_sell_pass(facts, text):
    assert errs(facts, text) == []


# ----------------------------------------------------------------------------- prompt
def test_v8_prompt():
    p = DB.prompt("critic", "critic", "{}")
    for ex in PASS_EXAMPLES:
        assert ex in p
    assert "이 틀로 쓴다" in p
    t = DB.prompt("opinion", "technical", "{}")
    assert "작은따옴표" in t
    assert (
        DB.PROMPT_VERSION in ("live-v8", "live-v9", "live-v10", "live-v11", "live-v12")
        and DB.MAX_CALLS == 24
    )
