"""The two-group cross debate, prompt live-v13 (decision record 37), with a scripted fake model:
grouped JSON parsing, item-level re-asks, the group B source rule, cross targeting, the conclusion
format and verdict quote, partial keep, the request cap and the message layout."""

import copy
import json
from pathlib import Path

import pytest

from soxl_alert.live import brief as LB
from soxl_alert.live import debate13 as D
from soxl_alert.live import gemini, telegram

FACTS = {
    "date": "2026-11-30",
    "stage": "정상",
    "technical": [
        {"name": "종가", "value": 39.6, "unit": "달러"},
        {"name": "전일 대비", "value": 8.29, "unit": "%"},
        {"name": "E밴드 상단", "value": 57.74, "unit": "달러"},
        {"name": "E밴드 하단", "value": 42.68, "unit": "달러"},
        {"name": "20일 이동평균(E밴드 중심)", "value": 50.21, "unit": "달러"},
        {"name": "5일 이동평균", "value": 36.8, "unit": "달러"},
        {"name": "RSI", "value": 39.27},
        {"name": "전일 RSI", "value": 44.44},
        {"name": "Signal", "value": 37.58},
        {"name": "스토캐스틱 %K", "value": 24.4},
        {"name": "스토캐스틱 %D", "value": 20.51},
        {"name": "20일선 산술", "direction": "하락 중"},
    ],
    "quant": [
        {"name": "경보 단계", "value": "정상"},
        {"name": "3일 기준 폭(±)", "value": 68, "unit": "%"},
        {"name": "오늘 변동성 분위", "value": 5, "unit": "분위(1~5)"},
    ],
    "regime": [
        {"name": "국면", "value": "고변동 · 하락 추세"},
        {"name": "VIX", "value": 21.96},
        {"name": "VIX 1년 순위", "value": 85, "unit": "%"},
        {"name": "SOXX 200일선 대비", "value": -14.48, "unit": "%"},
    ],
    "swing": [
        {"name": "스윙 판정", "value": "1/3 충족"},
        {"name": "볼린저 하단 복귀", "value": "미충족"},
        {"name": "RSI 과매도 교차", "value": "미충족"},
        {"name": "Sto 침체권 교차", "value": "충족"},
        {"name": "볼린저 %B", "value": 0.03},
        {"name": "볼린저 하단", "value": 39.2, "unit": "달러"},
        {"name": "볼린저 상단", "value": 61.22, "unit": "달러"},
        {"name": "볼린저 밴드폭 1년 순위", "value": 92, "unit": "%"},
        {"name": "중기 추세선(60일선)", "value": 45.1, "unit": "달러"},
        {"name": "중기 추세선과의 거리", "value": -12, "unit": "%"},
        {"name": "중기 추세선 5일 기울기", "value": "하락"},
    ],
    "swing_verdict": "1/3 충족",
}

GOOD = {
    "A": {
        "기술": "RSI가 Signal 위에 있고 %K가 %D를 상향 교차했습니다. 통상 단기 되돌림 신호로 봅니다.",  # noqa: E501
        "퀀트": "경보 단계는 정상이지만 3일 기준 폭이 넓고 변동성 분위가 가장 높습니다.",
        "국면": "VIX 1년 순위가 높고 SOXX가 200일선 아래에 있습니다. 국면은 고변동 하락 추세입니다.",  # noqa: E501
    },
    "B": {
        "밴드": "종가가 볼린저 하단 근처에 있고 밴드폭 순위가 높습니다.",
        "오실레이터": "스토캐스틱 %K가 침체권에서 %D를 상향 교차했고 RSI 과매도 교차는 없습니다.",
        "60일선": "종가는 중기 추세선 아래에 있고 중기 추세선의 기울기는 하락입니다.",
    },
    "cross": {
        "a_to_b": {
            "target": "오실레이터",
            "opinion": "고변동 하락 추세에서는 %K의 상향 교차를 반등 신호로 보기 어렵습니다.",
        },
        "b_to_a": {
            "target": "기술",
            "opinion": "종가가 볼린저 하단 근처라 기술 의견의 되돌림 해석은 단정하기 어렵습니다.",
        },
    },
    "answer": {
        "오실레이터": "수긍합니다. RSI가 Signal 위에 있지만 과매도 교차는 없어 이 해석은 제한적입니다.",  # noqa: E501
        "기술": "일부 수긍합니다. 5일 이동평균 아래라는 점에서 되돌림 해석은 아직 제한적입니다.",
    },
    "conclusion": {
        "agree": "두 그룹 모두 지금이 변동성이 큰 구간이라는 점에 동의합니다.",
        "disagree": "스윙 판정은 1/3 충족이며 추세·국면 그룹은 이를 신호로 보기 어렵다고 봅니다.",
        "watch": "종가가 볼린저 하단을 지키는지가 관전 포인트입니다.",
    },
}
MARKERS = {
    "A": "역할: 추세·국면 그룹",
    "B": "역할: 스윙 그룹",
    "cross": "역할: 교차 비판자",
    "answer": "역할: 지목된 분석가",
    "conclusion": "역할: 결론 작성자",
}


def reply(label: str, body: dict | None = None, stage: str = "정상") -> str:
    b = GOOD[label] if body is None else body
    if label in ("A", "B"):
        return json.dumps({"stage": stage, "opinions": b}, ensure_ascii=False)
    if label == "answer":
        return json.dumps({"stage": stage, "answers": b}, ensure_ascii=False)
    return json.dumps({"stage": stage, **b}, ensure_ascii=False)


class Fake:
    """Answers each call by its role marker; ``script[label]`` is a list of replies used in turn
    (then GOOD)."""

    def __init__(self, script=None):
        self.script = {k: list(v) for k, v in (script or {}).items()}
        self.prompts: list[tuple[str, str]] = []

    def __call__(self, prompt, tokens, env=None):
        label = next(k for k, m in MARKERS.items() if m in prompt)
        self.prompts.append((label, prompt))
        queue = self.script.get(label) or []
        raw = queue.pop(0) if queue else reply(label)
        return raw, {"finish_reason": "STOP", "model": "fake"}


def labels(f: Fake) -> list[str]:
    return [x[0] for x in f.prompts]


def test_five_calls_when_every_item_passes():
    f = Fake()
    c = D.run(FACTS, generate=f)
    assert c["valid"] and c["format"] == "v13" and not c["excluded"]
    assert labels(f) == ["A", "B", "cross", "answer", "conclusion"]
    assert set(c["opinions"]) == {*D.GROUP_A, *D.GROUP_B}
    assert c["critiques"]["cross_a"]["target"] == "oscillator"
    assert c["critiques"]["cross_b"]["target"] == "technical"
    assert set(c["answers"]) == {"answer_a", "answer_b"}
    assert c["conclusion"]["disagree"].startswith("스윙 판정은 1/3 충족")
    assert c["chars"] <= D.MAX_TOTAL_CHARS
    assert all(r["prompt_version"] == "live-v13" for r in c["rounds"])
    p = dict(f.prompts)
    assert "익절" in p["B"] and "저항선 매도" in p["B"]  # the trade-wording rule is in the prompt
    assert "1/3 충족" in p["conclusion"]


def test_only_the_violating_item_is_asked_again():
    bad = dict(GOOD["B"], 밴드="VIX가 높고 종가가 볼린저 하단 근처입니다.")  # a regime input
    f = Fake({"B": [reply("B", bad)]})
    c = D.run(FACTS, generate=f)
    assert labels(f) == ["A", "B", "B", "cross", "answer", "conclusion"]
    again = f.prompts[2][1]
    assert '"밴드": "<한국어>"' in again and '"오실레이터": "<한국어>"' not in again
    assert "regime input 'VIX'" in again
    assert c["valid"] and c["opinions"]["band"] == GOOD["B"]["밴드"]
    rec = [r for r in c["rounds"] if r["round"] == "B"]
    assert rec[0]["keys"] == list(D.GROUP_B) and rec[1]["keys"] == ["band"]


@pytest.mark.parametrize(
    ("role", "text", "why"),
    [
        ("밴드", "종가가 볼린저 하단 근처라 익절 구간으로 봅니다.", "trade advice term '익절'"),
        ("60일선", "종가와 중기 추세선의 이격이 큽니다.", "'이격' is not used"),
        ("60일선", "종가는 SOXX 200일선 아래에 있습니다.", "regime input"),
        ("60일선", "종가가 RSI 기준으로 낮은 편입니다.", "names none of its items"),
        ("밴드", "볼린저 %B가 낮아 저항선 매도 구간입니다.", "trade advice term '매도'"),
        ("오실레이터", "스윙 판정은 2/3 충족입니다.", "swing verdict '2/3'"),
    ],
)
def test_group_b_rules_reject_an_item(role, text, why):
    bad = dict(GOOD["B"], **{role: text})
    f = Fake({"B": [reply("B", bad), reply("B", bad)]})
    c = D.run(FACTS, generate=f)
    key = D.KO_ROLE[role]
    assert key not in c["opinions"] and c["excluded"][key]["code"] == "rejected"
    assert why in c["excluded"][key]["reason"]
    assert c["valid"]  # two of three swing opinions still passed: the debate goes on
    assert "cross" in labels(f)


def test_broken_group_json_drops_the_group_and_the_cross_debate():
    f = Fake({"B": ["not json", '{"stage": "정상", "opinions": "x"}']})
    c = D.run(FACTS, generate=f)
    assert c["valid"] and labels(f) == ["A", "B", "B", "conclusion"]
    assert all(c["excluded"][r]["code"] == "rejected" for r in D.GROUP_B)
    assert c["excluded"]["cross_a"]["code"] == "skipped"
    assert c["critiques"] == {} and c["answers"] == {}
    lines = LB.commentary_lines(c)
    i = lines.index("[교차 토론]")
    assert lines[i + 1] == "- 제외 (스윙 그룹의 통과 의견이 2개 미만)"
    assert "- 밴드: 제외 (규칙 위반)" in lines and lines[i + 2] == "결론:"


def test_a_missing_item_is_a_failed_item():
    partial = {k: v for k, v in GOOD["A"].items() if k != "퀀트"}
    f = Fake({"A": [reply("A", partial)]})
    c = D.run(FACTS, generate=f)
    assert labels(f)[:3] == ["A", "A", "B"] and c["opinions"]["quant"] == GOOD["A"]["퀀트"]
    assert '"퀀트": "<한국어>"' in f.prompts[1][1] and '"기술"' not in f.prompts[1][1]


def test_both_groups_failing_leaves_no_commentary():
    f = Fake({"A": ["x", "x"], "B": ["x", "x"]})
    c = D.run(FACTS, generate=f)
    assert not c["valid"] and c["code"] == "rejected" and labels(f) == ["A", "A", "B", "B"]


def test_a_critique_must_target_a_passed_opinion_of_the_other_group():
    wrong = copy.deepcopy(GOOD["cross"])
    wrong["a_to_b"]["target"] = "기술"  # its own group
    f = Fake({"cross": [reply("cross", wrong), reply("cross", wrong)]})
    c = D.run(FACTS, generate=f)
    assert (
        "cross_a" not in c["critiques"]
        and "is not one of the opinions" in (c["excluded"]["cross_a"]["reason"])
    )
    assert c["excluded"]["answer_a"]["code"] == "skipped"  # no critique, no answer
    assert set(c["answers"]) == {"answer_b"}
    assert '"a_to_b"' in f.prompts[3][1] and '"b_to_a"' not in f.prompts[3][1]  # re-ask: a_to_b
    lines = LB.commentary_lines(c)
    assert "- 추세·국면 → 스윙: 제외 (규칙 위반)" in lines
    assert not any(x.startswith("- 답변(오실레이터)") for x in lines)


def test_answers_keep_the_v12_answer_rules():
    echo = dict(GOOD["answer"], 기술=GOOD["cross"]["b_to_a"]["opinion"])  # repeats the critique
    f = Fake({"answer": [reply("answer", echo), reply("answer", echo)]})
    c = D.run(FACTS, generate=f)
    assert (
        "answer_b" not in c["answers"]
        and "repeats the critique" in (c["excluded"]["answer_b"]["reason"])
    )
    assert c["answers"]["answer_a"] == GOOD["answer"]["오실레이터"]
    assert any(x == "- 답변(기술): 제외 (규칙 위반)" for x in LB.commentary_lines(c))


def test_conclusion_quotes_the_verdict_in_three_one_sentence_parts():
    no_quote = dict(
        GOOD["conclusion"], disagree="추세·국면 그룹은 스윙 의견을 신호로 보기 어렵다고 봅니다."
    )
    f = Fake({"conclusion": [reply("conclusion", no_quote)]})
    c = D.run(FACTS, generate=f)
    assert labels(f)[-2:] == ["conclusion", "conclusion"] and c["conclusion"]
    assert "does not quote the swing verdict '1/3 충족'" in f.prompts[-1][1]
    lines = LB.commentary_lines(c)
    assert lines[-4:] == [
        "결론:",
        f"- 합의: {GOOD['conclusion']['agree']}",
        f"- 불일치: {GOOD['conclusion']['disagree']}",
        f"- 관전 포인트: {GOOD['conclusion']['watch']}",
    ]
    for bad, why in (
        (dict(GOOD["conclusion"], watch="종가는 볼린저 하단 근처입니다."), "conditional watch"),
        (dict(GOOD["conclusion"], agree="두 그룹이 같습니다. 변동성이 큽니다."), "one sentence"),
        (dict(GOOD["conclusion"], agree="스윙 판정은 2/3 충족입니다."), "swing verdict '2/3'"),
        (dict(GOOD["conclusion"], watch="곧 반등할 것으로 예상되는지 봅니다."), "prediction"),
    ):
        f = Fake({"conclusion": [reply("conclusion", bad), reply("conclusion", bad)]})
        c = D.run(FACTS, generate=f)
        assert c["valid"] and c["conclusion"] is None  # only the conclusion is dropped
        assert why in c["excluded"]["conclusion"]["reason"], why
        assert LB.commentary_lines(c)[-1] == "결론: 제외 (규칙 위반)"


def test_the_stage_is_locked_in_every_call():
    f = Fake({"A": [reply("A", stage="경고"), reply("A", stage="경고")]})
    c = D.run(FACTS, generate=f)
    assert all(c["excluded"][r]["code"] == "rejected" for r in D.GROUP_A)
    assert "differs from the T7 stage" in c["excluded"]["technical"]["reason"]


class Counting(Fake):
    def __init__(self, script=None, start=0):
        super().__init__(script)
        self.n = start

    def __call__(self, prompt, tokens, env=None):
        self.n += 1
        return super().__call__(prompt, tokens, env)

    def stats(self):
        return {"requests": self.n}


def test_the_request_cap_keeps_what_passed():
    f = Counting(start=gemini.REQUEST_CAP - 3)  # room for A, B and the cross call
    c = D.run(FACTS, generate=f)
    assert labels(f) == ["A", "B", "cross"]
    assert c["valid"] and len(c["critiques"]) == 2
    assert {c["excluded"][k]["code"] for k in ("answer_a", "answer_b", "conclusion")} == {"capped"}
    f = Counting(start=gemini.REQUEST_CAP)
    c = D.run(FACTS, generate=f)
    assert not c["valid"] and c["code"] == "request_cap" and labels(f) == []


def test_item_limits_follow_the_950_budget():
    assert D.budget(90, 0, D.LATER["A"], 3) == 90
    assert D.budget(80, 900, 0, 3) == 16  # (950 - 900) // 3
    assert D.budget(90, 600, D.LATER["cross"], 2) == 75  # (950 - 600 - 200) // 2
    assert D.budget(90, 940, 3, 2) == 0


def test_the_brief_routes_by_input_and_the_message_fits():
    assert LB.debate_for(FACTS) is D
    old = {k: v for k, v in FACTS.items() if k not in ("swing", "swing_verdict")}
    assert LB.debate_for(old) is LB.DB  # a pre-v13 follow-up or a day without swing values
    c = D.run(FACTS, generate=Fake())
    lines = LB.commentary_lines(c)
    assert lines[0] == "[추세·국면]" and lines[4] == "[스윙]" and lines[8] == "[교차 토론]"
    assert lines[9] == f"- 추세·국면 → 스윙(오실레이터 의견): {GOOD['cross']['a_to_b']['opinion']}"
    assert lines[10] == f"- 답변(오실레이터): {GOOD['answer']['오실레이터']}"
    text = "\n".join(lines)
    assert len(text) < telegram.MAX_CHARS
    summary = LB.commentary_summary(c, 1500)
    assert "결론 통과" in summary and "비판(추세·국면→스윙) 통과" in summary


class Adaptive(Fake):
    """GOOD replies with the day's stage and swing verdict put in (for a whole brief)."""

    def __call__(self, prompt, tokens, env=None):
        raw, usage = super().__call__(prompt, tokens, env)
        facts = json.loads(prompt.split("입력 JSON:\n", 1)[1].split("\n", 1)[0])
        raw = raw.replace("정상", facts["stage"]).replace("1/3 충족", facts["swing_verdict"])
        return raw, usage


def test_a_whole_brief_runs_live_v13_and_logs_the_swing_fields(tmp_path):
    import test_live_briefing as T

    from soxl_alert.config import load_config
    from soxl_alert.live import livelog

    root = T.root.__wrapped__(tmp_path)
    sent = []
    f = Adaptive()
    res = T.run(root, load_config(), send=True, post=T.ok_post(sent), use_llm=True, generate=f)
    assert res["status"] == "BRIEFED" and res["sent"]
    msg = res["message"]
    lines = msg.splitlines()
    i = next(k for k, x in enumerate(lines) if x.startswith("20일선: "))
    assert lines[i + 1].startswith("스윙 조건: ") and "/3 충족 (볼린저 하단 복귀 " in lines[i + 1]
    j = lines.index(LB.TITLE)
    assert lines[j + 1] == "[추세·국면]" and "[스윙]" in lines and "[교차 토론]" in lines
    assert "결론:" in lines and len(msg) <= telegram.MAX_CHARS
    assert labels(f) == ["A", "B", "cross", "answer", "conclusion"]
    out = json.loads(Path(res["json"]).read_text(encoding="utf-8"))
    assert out["commentary"]["format"] == "v13" and out["swing_conditions"]["available"]
    assert out["llm_input"]["swing_verdict"] == out["swing_conditions"]["verdict"]
    b = [e for e in livelog.entries(root / livelog.REL) if e["kind"] == "brief"][-1]
    assert b["swing_count"] == out["swing_conditions"]["count"]
    assert {b["swing_c1"], b["swing_c2"], b["swing_c3"]} <= {0, 1}
    assert b["commentary_summary_text"].startswith("합의: ")
