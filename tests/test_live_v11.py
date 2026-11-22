"""Commentary live-v11 (decision record 35 addendum 3): the 20-day line's present direction is
allowed in every role (the assumed-path phrase is still quoted verbatim by the technical opinion
only, and saying when or whether it turns is still refused); 약세 / 강세 / 하방·상방 압력 in a
present-state sentence; the 200-day line by any name as a regime input; a 150-character summary;
the overrun stated on the re-ask. Uses the scheduled briefs of 2026-11-12 and 2026-11-13 (live-v10)
copied verbatim from the live-log branch. No network."""

import hashlib
import json

import pytest
from conftest import ROOT

from soxl_alert.live import brief as LB
from soxl_alert.live import debate as DB

FIX = ROOT / "tests/fixtures/live"
SHA = {
    "2026-11-12": "65eb51151c7d17df814c0c390bc2fa131cce99a0f8a3142b18b956c924d070a0",
    "2026-11-13": "86497c332d3e6ddfb0ac1ab50eb12c018c12cd55690a4f716ff1b2e28e90dd96",
}
ENV = {"GEMINI_API_KEY": "AIzaFAKEKEY1234567890"}


def load(day):
    path = FIX / f"brief_{day}_v10_send.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == SHA[day]
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def b12():
    return load("2026-11-12")


@pytest.fixture
def b13():
    return load("2026-11-13")


def rounds(b, kind, role=None):
    return [
        r
        for r in b["commentary"]["rounds"]
        if r["kind"] == kind and (role is None or r["role"] == role)
    ]


def errs(facts, text, kind, role, target="기술", limit=None):
    data = {"stage": facts["stage"], "opinion": text}
    if kind == "critic":
        data["target"] = target
    return DB.check_reply(
        data, facts, DB.allowed_numbers(facts), kind, ("기술", "퀀트", "국면"), limit, role=role
    )


# ----------------------------------------------------------------------------- 20-day line state
def test_the_1112_critique_now_passes(b12):
    f = b12["llm_input"]
    first, second = rounds(b12, "critic")
    assert "paraphrased ('하락')" in first["errors"][0]  # refused under v10
    p = first["parsed"]
    assert errs(f, p["opinion"], "critic", "critic", p["target"]) == []
    # quoting the assumed-path phrase outside the technical opinion stays refused
    q = second["parsed"]
    assert any("outside the technical opinion" in e for e in errs(f, q["opinion"], "critic",
               "critic", q["target"]))  # fmt: skip


@pytest.mark.parametrize(
    "text,kind,role",
    [
        ("20일선은 하락 중입니다.", "opinion", "quant"),
        ("20일선이 하락하고 있어 변동성이 큰 상태입니다.", "opinion", "quant"),
        ("20일선 하락 중이라 이 반등 신호는 신뢰도가 낮을 수 있습니다.", "critic", "critic"),
        # a critique sentence that only states the line's direction (no frame needed)
        (
            "20일선이 하락하고 있습니다. 고변동에서는 이 반등 신호를 보기 어렵습니다.",
            "critic",
            "critic",
        ),  # fmt: skip
        (
            "오늘은 20일선이 하락하고 있습니다. E밴드 하단을 되찾는지가 관전 포인트입니다.",
            "summary",
            "summary",
        ),  # fmt: skip
        (
            "오늘은 고변동 상태입니다. 20일선 기울기가 바뀌는지가 관전 포인트입니다.",
            "summary",
            "summary",
        ),  # fmt: skip
    ],
)
def test_the_lines_present_direction_passes(b12, text, kind, role):
    assert errs(b12["llm_input"], text, kind, role) == []


@pytest.mark.parametrize(
    "text,role",
    [
        ("20일선은 곧 전환될 것입니다.", "technical"),
        ("20일선은 하락 중이지만 곧 상승 전환될 수 있습니다.", "quant"),
        ("20일선 산술상 3일 뒤 방향이 바뀝니다.", "technical"),
        ("20일선이 10일 안에 꺾이지 않습니다.", "regime"),
        ("20일선은 하락 중이며 이후 회복할 것으로 봅니다.", "quant"),
    ],
)
def test_the_assumed_path_paraphrase_stays_refused(b12, text, role):
    e = errs(b12["llm_input"], text, "opinion", role)
    assert any("20-day line" in x or "prediction" in x or "direction claim" in x for x in e), e


def test_the_technical_opinion_still_quotes_the_phrase_exactly(b12):
    f = b12["llm_input"]
    tech = rounds(b12, "opinion", "technical")[0]["parsed"]["opinion"]
    assert errs(f, tech, "opinion", "technical") == []
    changed = tech.replace("'가격이 그대로면 10일 안 전환 없음'", "가격이 그대로면 전환 없음")
    assert any("20-day line phrase" in x for x in errs(f, changed, "opinion", "technical"))


# ----------------------------------------------------------------------------- state words
def test_the_1113_regime_replies_now_pass(b13):
    f = b13["llm_input"]
    first, second = rounds(b13, "opinion", "regime")
    assert "'약세' needs '통상'" in first["errors"][0]
    assert "'이동평균'" in second["errors"][0]
    for r in (first, second):
        assert errs(f, r["parsed"]["opinion"], "opinion", "regime") == []


@pytest.mark.parametrize(
    "text",
    [
        "고변동 하락 추세 국면에서 약세가 이어질 것입니다.",
        "SOXX가 200일선 아래라 하방 압력이 지속될 수 있습니다.",
        "VIX 순위가 높아 약세가 심화될 수 있는 상태입니다.",
        "고변동 국면이라 강세로 돌아설 가능성이 있습니다.",
    ],
)
def test_a_state_word_beside_a_prediction_is_refused(b13, text):
    e = errs(b13["llm_input"], text, "opinion", "regime")
    assert any("prediction" in x or "direction claim" in x for x in e), e


def test_a_state_word_outside_a_present_state_sentence_needs_the_usual_form(b13):
    f = b13["llm_input"]
    e = errs(f, "SOXX가 200일선 아래이고 VIX도 높아 약세 흐름으로.", "opinion", "regime")
    assert any("present-state word" in x for x in e)
    ok = "SOXX가 200일선 아래이고 VIX가 높아 통상 약세 흐름으로 봅니다."
    assert errs(f, ok, "opinion", "regime") == []


@pytest.mark.parametrize(
    "text",
    [
        "고변동 하락 추세 국면에서 SOXX가 200일선 아래라 하방 압력을 받고 있습니다.",
        "VIX 순위가 높고 SOXX가 200일선 아래에 있어 반도체 쪽은 약세에 있습니다.",
        "VIX 순위가 높고 고변동 국면이라 강세는 아닌 상태입니다.",
    ],
)
def test_state_words_in_present_state_sentences_pass(b13, text):
    assert errs(b13["llm_input"], text, "opinion", "regime") == []


# ----------------------------------------------------------------------------- 200-day line
def test_the_200_day_line_by_any_name_is_a_regime_input(b13):
    f = b13["llm_input"]
    for name in ("200일 이동평균선", "200일 이동평균", "200일선"):
        text = f"고변동 하락 추세 국면이고 SOXX는 {name} 아래에 있습니다."
        assert errs(f, text, "opinion", "regime") == [], name
    # the name alone counts as the 200-day position (with the regime name: two kinds)
    assert errs(f, "고변동 국면이고 200일 이동평균선 아래입니다.", "opinion", "regime") == []


@pytest.mark.parametrize(
    "text,term",
    [
        ("고변동 국면이고 SOXX가 200일선 아래이며 RSI도 낮은 편입니다.", "RSI"),
        ("고변동 국면이고 SOXX가 200일선 아래이며 20일 이동평균도 아래입니다.", "이동평균"),
        ("고변동 국면이고 VIX가 높으며 종가가 E밴드 하단 아래입니다.", "E밴드"),
    ],
)
def test_other_technical_indicators_stay_out_of_the_regime_opinion(b13, text, term):
    e = errs(b13["llm_input"], text, "opinion", "regime")
    assert any("technical indicator" in x and term in x for x in e), e


# ----------------------------------------------------------------------------- length
def summary_of(n):
    head = "오늘은 고변동 상태입니다. E밴드 하단을 되찾는지가 관전 포인트"
    text = head + "이" * (n - len(head) - 4) + "입니다."
    assert len(text) == n
    return text


def test_the_summary_limit_is_150(b12):
    f = b12["llm_input"]
    assert DB.MAX_CHARS["summary"] == 150 and DB.MAX_TOTAL_CHARS == 600
    assert errs(f, summary_of(150), "summary", "summary") == []
    e = errs(f, summary_of(151), "summary", "summary")
    assert e == ["too long: 151 characters (limit 150)"]
    assert DB.round_limit("summary", 276, 0) == 150 and DB.round_limit("summary", 480, 0) == 120


def test_the_1112_summary_now_fits(b12):
    f = b12["llm_input"]
    second = rounds(b12, "summary")[1]
    assert second["errors"] == ["too long: 121 characters (limit 120)"]
    used = sum(len(x) for x in b12["commentary"]["opinions"].values())
    limit = DB.round_limit("summary", used, 0)
    assert used == 276 and limit == 150
    assert errs(f, second["parsed"]["opinion"], "summary", "summary", limit=limit) == []


def scripted(b, replies, prompts):
    ops = {r["role"]: r["parsed"]["opinion"] for r in rounds(b, "opinion") if not r["errors"]}
    seen = {}

    def gen(p, n, env=None):
        prompts.append(p)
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
        seq = replies.get(key) or [ops[key]]
        d = seq[min(i, len(seq) - 1)]
        d = d if isinstance(d, dict) else {"opinion": d}
        return json.dumps({"stage": "정상", **d}, ensure_ascii=False), {"finish_reason": "STOP"}

    gen.seen = seen
    return gen


def test_the_re_ask_says_by_how_much_to_shorten(b12):
    prompts = []
    crit = rounds(b12, "critic")[0]["parsed"]
    replies = {
        "critic": [crit],
        "answer": [
            "VIX 1년 순위까지 보면 그 지적을 받아들이며 이 상승 신호는 신뢰하기 어렵습니다."
        ],
        "summary": [summary_of(160), summary_of(140)],
    }
    g = scripted(b12, replies, prompts)
    c = DB.run(b12["llm_input"], env=ENV, generate=g)
    assert c["valid"] and not c["partial"] and g.seen["summary"] == 2
    second = [p for p in prompts if "역할: 요약자" in p][1]
    assert "글자 수를 10자 이상 줄여 150자 이하로 쓴다." in second


def test_the_1112_run_under_v11_keeps_everything(b12):
    crit = rounds(b12, "critic")[0]["parsed"]
    replies = {
        "critic": [crit],
        "answer": [
            "VIX 1년 순위까지 보면 그 지적을 받아들이며 이 상승 신호는 신뢰하기 어렵습니다."
        ],
        "summary": [rounds(b12, "summary")[1]["parsed"]["opinion"]],
    }
    c = DB.run(b12["llm_input"], env=ENV, generate=scripted(b12, replies, []))
    assert c["valid"] and not c["partial"] and c["critique"]["text"] == crit["opinion"]
    assert c["summary"] == rounds(b12, "summary")[1]["parsed"]["opinion"]
    alert = {"as_of": "2026-11-12", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    assert "제외" not in LB.message(alert, {}, None, c)


def test_the_1113_run_under_v11_keeps_the_regime_opinion(b13):
    regime_first = rounds(b13, "opinion", "regime")[0]["parsed"]["opinion"]
    c13 = b13["commentary"]
    replies = {
        "regime": [regime_first],
        "critic": [{"target": "기술", "opinion": c13["critique"]["text"]}],
        "answer": [c13["answer"]],
        "summary": [c13["summary"]],
    }
    g = scripted(b13, replies, [])
    c = DB.run(b13["llm_input"], env=ENV, generate=g)
    assert c["valid"] and not c["partial"] and c["opinions"]["regime"] == regime_first
    assert g.seen["regime"] == 1


# ----------------------------------------------------------------------------- prompt
def test_v11_prompts(b12):
    j = json.dumps(b12["llm_input"], ensure_ascii=False)
    p = DB.prompt("opinion", "quant", j)
    assert "20일선의 지금 방향" in p and "약세·강세·하방 압력·상방 압력" in p
    r = DB.prompt("opinion", "regime", j)
    assert "200일 이동평균선이라고 써도 된다" in r
    s = DB.prompt("summary", "summary", j)
    assert "150자 이하" in s and "지금 방향(예: 하락 중)" in s
    assert DB.PROMPT_VERSION in ("live-v11", "live-v12") and DB.MAX_CALLS == 24
