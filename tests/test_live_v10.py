"""Commentary live-v10 (decision record 35 addendum 2): the signal-judging frame is allowed in the
summary, and an answer must not repeat the critique (character 3-gram similarity below 0.6) and
must name an input item the critique did not. Uses the scheduled brief of 2026-11-11 (run
43112328953, live-v9) copied verbatim from the live-log branch (live/briefs/2026-11-11.json).
No network."""

import json

import pytest
from conftest import ROOT

from soxl_alert.live import brief as LB
from soxl_alert.live import debate as DB
from soxl_alert.live import repetition

FIXTURE = ROOT / "tests/fixtures/live/brief_2026-11-11_v9_send.json"
SHA256 = "b0e7dcc1ad493d1380d7310cb7bbfdec7a5fe9f0e40d421b3cd0ffdfc313099b"
ENV = {"GEMINI_API_KEY": "AIzaFAKEKEY1234567890"}
ALERT = {"as_of": "2026-11-11", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}


@pytest.fixture
def brief():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def facts(brief):
    return brief["llm_input"]


@pytest.fixture
def c1111(brief):
    return brief["commentary"]


def errs(facts, text, kind, role, critique=None, target="기술"):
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
        critique=critique,
    )


def test_the_fixture_is_the_live_log_file(c1111):
    import hashlib

    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == SHA256
    assert c1111["valid"] and c1111["summary"] is None
    assert c1111["excluded"]["summary"]["code"] == "rejected"
    assert all(r["prompt_version"] == "live-v9" for r in c1111["rounds"])


# ----------------------------------------------------------------------------- summary frame
def test_the_1111_summaries_pass_under_v10(facts, c1111):
    rounds = [r for r in c1111["rounds"] if r["kind"] == "summary"]
    assert len(rounds) == 2
    for r in rounds:
        assert any("'반등' needs '통상'" in e for e in r["errors"])  # refused under v9
        assert errs(facts, r["parsed"]["opinion"], "summary", "summary") == []


@pytest.mark.parametrize(
    "text",
    [
        "오늘은 고변동 국면이라 반등할 것으로 보기 어렵습니다. E밴드 하단을 되찾는지 봅니다.",
        "%K의 %D 상향 교차는 반등 신호로 보기 어렵지만 곧 반등할 수 있습니다. 종가가 "
        "E밴드 하단을 되찾는지 봅니다.",
        "%K의 %D 상향 교차를 반등 신호로 보기 어려워 반등 가능성은 낮습니다. E밴드 하단을 "
        "되찾는지 봅니다.",
        "이 반등 신호는 신뢰도가 낮을 수 있으므로 매수는 이릅니다. E밴드 하단을 되찾는지 봅니다.",
    ],
)
def test_predictions_and_advice_stay_refused_in_a_summary(facts, text):
    e = errs(facts, text, "summary", "summary")
    assert any(
        "prediction" in x or "direction claim" in x or "advice" in x or "probability" in x
        for x in e
    ), e


def test_a_summary_without_frame_or_usual_form_is_still_refused(facts):
    e = errs(facts, "오늘은 반등 구간입니다. E밴드 하단을 되찾는지 봅니다.", "summary", "summary")
    assert any("usual interpretation or frame" in x for x in e)


def test_a_summary_still_needs_a_watch_point(facts):
    e = errs(facts, "오늘은 이 반등 신호를 보기 어렵습니다.", "summary", "summary")
    assert any("watch point" in x for x in e)


# ----------------------------------------------------------------------------- answer novelty
def test_the_1111_answer_is_refused(facts, c1111):
    crit = c1111["critique"]["text"]
    ans = c1111["answer"]
    info = DB.answer_novelty(ans, crit)
    assert info["similarity"] == 0.464 < DB.ANSWER_SIMILARITY_MAX  # not by similarity
    assert info["new_items"] == []  # %K, %D and the regime were all in the critique
    e = errs(facts, ans, "answer", "technical", critique=crit)
    assert e == ["answer names no input item the critique did not (bring a new one)"]


def test_a_rebuttal_with_a_new_item_passes(facts, c1111):
    crit = c1111["critique"]["text"]
    ans = (
        "RSI가 Signal 위에 있다는 점까지 보면 이 교차를 반등 신호로 단정하기 어렵다는 지적은 "
        "지나칠 수 있습니다."
    )
    info = DB.answer_novelty(ans, crit)
    assert info["new_items"] == ["RSI", "Signal"] and info["similarity"] < 0.3
    assert errs(facts, ans, "answer", "technical", critique=crit) == []


def test_an_agreement_with_a_new_item_passes(facts, c1111):
    crit = c1111["critique"]["text"]
    ans = "비판을 받아들입니다. VIX 1년 순위까지 보면 이 교차를 반등 신호로 보기 어렵습니다."
    assert DB.answer_novelty(ans, crit)["new_items"] == ["VIX 1년 순위", "VIX"]
    assert errs(facts, ans, "answer", "technical", critique=crit) == []


def test_a_near_copy_is_refused_by_similarity(facts, c1111):
    crit = c1111["critique"]["text"]
    ans = crit.replace("어렵습니다.", "어렵다는 RSI 지적에 동의합니다.")
    info = DB.answer_novelty(ans, crit)
    assert info["new_items"] == ["RSI"] and info["similarity"] >= 0.6
    e = errs(facts, ans, "answer", "technical", critique=crit)
    assert len(e) == 1 and "repeats the critique" in e[0]


@pytest.mark.parametrize(
    "text,items",
    [
        ("전일 RSI보다 RSI가 낮습니다.", ["전일 RSI", "RSI"]),
        ("전일 RSI가 높았습니다.", ["전일 RSI"]),
        ("SOXX가 200일선 아래이고 20일선 산술은 그대로입니다.", ["200일선", "20일선 산술", "SOXX"]),
        ("E밴드 하단과 20일 이동평균", ["E밴드 하단", "20일 이동평균"]),
        ("고변동 하락 추세 국면", ["국면"]),
        ("스토캐스틱 %K의 %D 상향 교차", ["스토캐스틱 %K", "스토캐스틱 %D"]),
    ],
)
def test_input_items_are_read_by_fixed_spellings(text, items):
    assert DB.input_items(text) == items


def test_the_answer_is_checked_only_against_its_critique(facts):
    # an opinion or a summary is not judged for novelty
    plain = "스토캐스틱 %K의 %D 상향 교차는 통상 반등 신호로 봅니다."
    assert errs(facts, plain, "opinion", "technical", critique=plain) == []


# ----------------------------------------------------------------------------- the run
def scripted(c1111, answers):
    """The 2026-11-11 replies as they passed, the answer from ``answers`` in turn."""
    ops = c1111["opinions"]
    seen = {"answer": 0}

    def gen(p, n, env=None):
        if "역할: 요약자" in p:
            text = [r for r in c1111["rounds"] if r["kind"] == "summary"][0]["parsed"]["opinion"]
            d = {"opinion": text}
        elif "역할: 비판자" in p:
            d = {"target": "기술", "opinion": c1111["critique"]["text"]}
        elif "위 비판은 너의 의견에 대한 것이다" in p:
            i = seen["answer"]
            seen["answer"] += 1
            d = {"opinion": answers[min(i, len(answers) - 1)]}
        else:
            role = next(r for r, t in DB.TITLES.items() if f"역할: {t}" in p)
            d = {"opinion": ops[role]}
        return json.dumps({"stage": "정상", **d}, ensure_ascii=False), {"finish_reason": "STOP"}

    gen.seen = seen
    return gen


def test_the_1111_run_under_v10(facts, c1111):
    g = scripted(c1111, [c1111["answer"]])
    c = DB.run(facts, env=ENV, generate=g)
    assert c["valid"] and c["partial"] and g.seen["answer"] == 2  # asked once more
    assert c["answer"] is None and "no input item" in c["excluded"]["answer"]["reason"]
    assert c["summary"] and c["critique"] and len(c["opinions"]) == 3
    rec = [r for r in c["rounds"] if r["kind"] == "answer"]
    assert [r["answer_novelty"]["new_items"] for r in rec] == [[], []]
    assert c["answer_critique_similarity"] is None
    msg = LB.message(ALERT, {}, None, c)
    assert "- 답변(기술): 제외 (규칙 위반)" in msg and "요약: 오늘 국면은" in msg


def test_an_answer_fixed_on_the_second_ask_is_kept_with_its_similarity(facts, c1111):
    better = "비판을 받아들입니다. VIX 1년 순위까지 보면 이 교차를 반등 신호로 보기 어렵습니다."
    c = DB.run(facts, env=ENV, generate=scripted(c1111, [c1111["answer"], better]))
    assert c["valid"] and not c["partial"] and c["answer"] == better
    assert c["answer_critique_similarity"] == round(
        repetition.jaccard(better, c1111["critique"]["text"]), 3
    )
    asks = [r for r in c["rounds"] if r["kind"] == "answer"]
    assert "no input item" in asks[0]["errors"][0] and asks[1]["errors"] == []


def test_v10_prompts(facts):
    j = json.dumps(facts, ensure_ascii=False)
    a = DB.prompt("answer", "technical", j)
    assert "비판 문장을 되풀이하지 않는다" in a and "비판에 없던 입력 항목" in a
    s = DB.prompt("summary", "summary", j)
    assert "신뢰도를 평가하는 문장" in s and "보기 어렵습니다" in s
    assert DB.PROMPT_VERSION in ("live-v10", "live-v11", "live-v12") and DB.MAX_CALLS == 24
