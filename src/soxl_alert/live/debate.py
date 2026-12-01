"""Commentary on the day's numbers (decision records 23-3, 28, 29, 33; master plan section 5).

Rounds (live-v6, the v5 structure): opinions from Technical, Quant and Regime -> a Critic picks one
of the passed opinions and argues against it -> the named role answers -> a summary of the day.
Inputs are the day's numbers in a human-readable form (``llminput``) only; no news, web or tools.
Records reuse the Phase 4 structure (prompt SHA-256, verbatim reply, parsed JSON, errors, usage).

The LLM cannot change the T7 stage. Every reply must state today's Korean stage exactly, may name
no English stage and no other stage, may write only numbers present in the input (or a small list
of structural integers), no variable names, no backtest-record talk, no future direction, and must
keep to its length. A round that still fails after one re-ask is left out (decision record 28):
an opinion drops that role; a failed critique drops the critique and the answer; an answer whose
role is gone is skipped. Fewer than two passed opinions, a failed summary or a failed call discards
the whole commentary. No failed reply is ever shown. The final stage is always the T7 value.

live-v6 (decision record 33): the usual interpretation of an indicator state is allowed only
in the form "통상 ~로 본다 / 해석한다 / 여겨진다"; predictions, probabilities, target prices,
trade advice and any paraphrase of the 20-day line arithmetic (record 32) stay refused; a reply
repeats at most two input values; a critique must give a reason; a summary must name a
conditional watch point; the
lengths share a 600-character budget.

The LLM is never used on past dates: its training data may contain what happened after them.
"""

from __future__ import annotations

import json
import re
import time

from soxl_alert.agents.debate import Debate, sha256_text
from soxl_alert.live import gemini, repetition, secrets
from soxl_alert.live.llminput import ROLE_KO, STAGE_KO

# v12: 36; v11: 35 addendum 3; v10: 35 addendum 2; v9: 35; v8: 33 addendum 3; v7: addendum 2;
# v6: 32, 33; v5: debate (29)
PROMPT_VERSION = "live-v12"
ROUND_ASKS = 2  # a violating round is asked once more, with the violation stated (record 24-4)
ROUNDS = 6  # three opinions, one critique, one answer, one summary
MAX_RULE_CALLS = ROUNDS * ROUND_ASKS  # 12
# A reply cut by the output limit (finishReason MAX_TOKENS) is asked once more with twice the
# limit, counted apart from the rule re-asks (decision record 27).
TRUNCATION_RETRIES = 1
MAX_CALLS = MAX_RULE_CALLS * (1 + TRUNCATION_RETRIES)  # 24 (each with 1 transport retry: 48 HTTP)
# The limit includes thinking tokens; the first live run spent ~575 of 600 on thinking
# (decision record 27). Thinking is set to the model's lowest level in ``gemini``.
MAX_OUTPUT_TOKENS = 2048
TRUNCATED = "MAX_TOKENS"
MAX_INPUT_CHARS = 8000
STAGES = ("ABSTAIN", "NORMAL", "WATCH", "WARNING", "HIGH ALERT")
# 80 added 2026-11-09 (decision record 24-4): the stochastic overbought line (20, the oversold
# line, was already present); no other value was added.
STRUCTURAL_INTEGERS = {1, 2, 3, 4, 5, 9, 10, 12, 14, 15, 20, 30, 50, 60, 70, 80, 130, 200, 252}
# Future-tense direction claims (decision record 24-2): the next-day frequencies are past
# frequencies, never a forecast of the direction.
DIRECTION_CLAIMS = (
    "상승할",
    "하락할",
    "급등할",
    "급락할",
    "반등할",
    "오를 ",
    "오를것",
    "오를 것",
    "떨어질",
    "내릴 ",
    "상승 전망",
    "하락 전망",
    "상승이 예상",
    "하락이 예상",
    "상승 가능성이 높",
    "하락 가능성이 높",
)
# A number in a reply: digits not glued to a Latin letter or underscore before them, so names such
# as "T7", "MA20" or "rv_20" are not read as numbers (decision record 27, addendum).
NUMBER = re.compile(r"(?<![A-Za-z_])-?\d+(?:\.\d+)?")
OPINION_ROLES = ("technical", "quant", "regime")
MIN_OPINIONS = 2  # fewer passed opinions -> no commentary at all (decision record 28)
MAX_SENTENCES = 2
# Characters per reply (decision records 29, 33): every reply at most 120, the whole commentary at
# most 600; a round may use what the earlier rounds left while 80 stays for each later round.
MAX_CHARS = {"opinion": 120, "critic": 120, "answer": 120, "summary": 150}  # summary: 35 add. 3
TOO_LONG = re.compile(r"too long: (\d+) characters \(limit (\d+)\)")
MIN_CHARS_RESERVED = 80
MAX_TOTAL_CHARS = 600
MAX_VALUES = 2  # input values one reply may repeat (decision record 33)
# The usual interpretation (decision record 33): these words only in a sentence with "통상" and a
# "~로 본다 / 해석한다 / 해석된다 / 여겨진다" form (or the noun "해석", as in a critique).
INTERPRETATION_WORDS = (
    "반등",
    "조정",
    "되돌림",
    "상승 신호",
    "하락 신호",
    "매수 신호",
    "매도 신호",
    "상승 전환",
    "하락 전환",
    "추세 전환",
)
# Decision record 35: 과매수 / 과매도 are the definitional names of an RSI / stochastic state,
# allowed without the usual form, but not in a sentence with a prediction form.
DEFINITION_WORDS = ("과매수", "과매도")
DEFINITION_PREDICTION = (
    "곧",
    "오를",
    "내릴",
    "반등할",
    "상승할",
    "하락할",
    "회복할",
    "반등하겠",
    "오르겠",
    "내리겠",
    "상승하겠",
    "하락하겠",
)
# Decision record 35: indicator names the input does not carry (a fixed list).
FOREIGN_INDICATORS = (
    "골든크로스",
    "골든 크로스",
    "데드크로스",
    "데드 크로스",
    "MACD",
    "볼린저",
    "일목",
    "이격도",
    "CCI",
    "ADX",
    "OBV",
    "피보나치",
    "엘리엇",
)
# Decision record 35 addendum 2: an answer brings an input item the critique did not use and
# does not repeat it. Items are recognised by fixed spellings, the more specific first (a matched
# spelling is removed before the next item is looked for, so "전일 RSI" is not also "RSI").
ANSWER_SIMILARITY_MAX = 0.6
INPUT_ITEM_TERMS = (
    # decision record 37: the swing group's items, before E밴드 ("볼린저 밴드 하단" is not E밴드)
    ("볼린저 하단", ("볼린저 하단", "볼린저 밴드 하단", "하단 복귀")),
    ("볼린저 상단", ("볼린저 상단", "볼린저 밴드 상단")),
    ("볼린저 %B", ("%B",)),
    ("볼린저 밴드폭", ("밴드폭",)),
    ("스윙 판정", ("/3 충족", "스윙 판정", "스윙 조건")),
    ("중기 추세선", ("중기 추세선", "60일선", "60일 이동평균")),
    ("전일 RSI", ("전일 RSI", "전날 RSI")),
    ("E밴드 하단", ("E밴드 하단", "밴드 하단")),
    ("E밴드 상단", ("E밴드 상단", "밴드 상단")),
    ("20일 이동평균", ("20일 이동평균", "E밴드 중심", "20일 평균")),
    ("5일 이동평균", ("5일 이동평균", "5일 평균", "5일선")),
    ("200일선", ("200일 이동평균선", "200일 이동평균", "200일선")),
    ("20일선 산술", ("20일선 산술", "20일선", "산술")),
    ("SOXL 20일 변동성", ("20일 변동성", "연율 변동성")),
    ("VIX 1년 순위", ("1년 순위",)),
    ("VIX", ("VIX", "변동성지수")),
    ("변동성 분위", ("변동성 분위", "분위")),
    ("RSI", ("RSI",)),
    ("Signal", ("Signal", "시그널")),
    ("스토캐스틱 %K", ("%K", "스토캐스틱", "Sto 침체권", "침체권")),
    ("스토캐스틱 %D", ("%D",)),
    ("종가", ("종가",)),
    ("전일 대비", ("전일 대비", "전일대비")),
    ("경보 단계", ("경보 단계", "경보")),
    ("3일 기준 폭", ("기준 폭", "기준폭")),
    ("다음 거래일 빈도", ("다음 거래일", "±5%")),
    ("최근 3년", ("최근 3년",)),
    ("국면", ("국면", "고변동", "저변동", "중간 변동", "상승 추세", "하락 추세")),
    ("SPY", ("SPY",)),
    ("QQQ", ("QQQ",)),
    ("SOXX", ("SOXX",)),
)
ANSWER_RULE = (
    "비판 문장을 되풀이하지 않는다. 수긍한다면 비판에 없던 입력 항목을 근거로 하나 더 들고, "
    "반박한다면 비판에 없던 입력 항목을 근거로 든다."
)
CROSS_RULE = (
    "스토캐스틱 교차는 '%K의 %D 상향 교차' 또는 '%K의 %D 하향 교차'로 쓴다. 골든크로스·데드크로스·"
    "MACD처럼 입력에 없는 지표 이름은 쓰지 않는다."
)
USUAL_FORM = re.compile(
    r"(으로|로)\s*(본다|봅니다|해석한다|해석합니다|해석된다|해석됩니다|여겨진다|여겨집니다)"
)
PREDICTION_TERMS = (
    "할 것",
    "될 것",
    "일 것",
    "갈 것",
    "올 것",
    "예상",
    "전망",
    "가능성",
    "확률",
    "목표가",
    "목표 가격",
    "목표치",
)
ADVICE_TERMS = (  # 33, extended by addendum 3
    "위험 관리",
    "전략",
    "대응",
    "비중",
    "진입",
    "청산",
    "손절",
    "익절",
    "매수",
    "매도",
    "사라",
    "팔라",
)
# Fixed indicator wording removed before the advice scan (addendum 3); 과매수 / 과매도 are
# interpretation words, not advice.
ADVICE_EXCEPTIONS = (
    "매수·매도 압력",
    "매수/매도 압력",
    "매수 압력",
    "매도 압력",
    "매수세",
    "매도세",
    "매수 신호",
    "매도 신호",
    "과매수",
    "과매도",
)
ARITH_NAME = "20일선 산술"
ARITH_MENTIONS = ("20일선", "산술")
# 35 addendum 3: in a sentence naming the 20-day line, words about WHEN or WHETHER it turns (the
# assumed path, quoted verbatim by the technical opinion only); its present direction ("하락 중",
# "하락하고 있습니다") is allowed in every role.
ARITH_PARAPHRASE = (
    "전환",
    "바뀌",
    "돌아서",
    "꺾",
    "곧",
    "뒤",
    "후에",
    "이내",
    "안에",
    "오를",
    "내릴",
    "오르겠",
    "내리겠",
    "반등할",
    "상승할",
    "하락할",
    "회복할",
)
# A conditional watch point ("20일선 기울기가 바뀌는지") asks, it does not say when: not counted.
ARITH_WATCH = re.compile(r"(전환되|전환하|바뀌|돌아서|꺾이|꺾|회복하)(는지|할지|하는지|될지)")
# 35 addendum 3: present-state words, allowed without the usual form in a sentence that describes
# the present ("~입니다" / "~있습니다"), never beside a prediction form.
STATE_WORDS = ("약세", "강세", "하방 압력", "상방 압력")
STATE_FORM = re.compile(r"(입니다|있습니다)[.!?。]?\s*$")
STATE_PREDICTION = (
    "이어질",
    "지속될",
    "계속될",
    "커질",
    "확대될",
    "심화될",
    "강해질",
    "약해질",
)
# 35 addendum 3: the 200-day line is a regime input, whatever it is called.
REGIME_MA_TERMS = ("200일 이동평균선", "200일 이동평균", "200일선")
# Addendum 2: an evaluative word that lets a critique / answer name an interpretation the
# addressed opinion made (superseded by addendum 3's frame, kept for reference).
EVAL_TERMS = ("해석", "신호", "본다", "봅니다", "약하", "약할", "제한적")
# Addendum 3: in a critique / answer a direction word stands only in a sentence that judges a
# signal or an interpretation ("신호" / "해석") with one of these fixed evaluative phrases.
FRAME_EVAL = (
    "보기 어렵",
    "약할 수 있",
    "신뢰도가 낮",
    "제한적",
    "유효하다고 봅",
    "근거가 부족",
    "신뢰하기 어렵",
    "단정하기 어렵",
)
FRAME_EXAMPLES = (
    "하락 추세와 높은 변동성에서는 과매도 해석을 반등 신호로 보기 어렵습니다.",
    "SOXX가 200일선 아래에 있어 이 반등 신호는 신뢰도가 낮을 수 있습니다.",
)
DIRECTION_WORDS_CA = ("상승", "하락")  # added to the interpretation words in critiques / answers
NAME_PHRASES = ("상승 추세", "하락 추세", "상승 중", "하락 중")  # regime / line names, not claims
QUOTED = re.compile(r"[‘']([^’']*)[’']")
# Addendum 2: technical-group items the regime opinion may not use.
TECHNICAL_TERMS = ("RSI", "Signal", "스토캐스틱", "%K", "%D", "E밴드", "이동평균")
REASON_TERMS = (
    "통상",
    "해석",
    "약할",
    "약하",
    "맥락",
    "때문",
    "이유",
    "한계",
    "과장",
    "어렵",
    "다를",
    "달리",
    "아니라",
    "신뢰",
)
WATCH_POINT = re.compile(r"(는지|은지|할지|일지|인지)")
# A number glued to 년 or 일 names a period or a line ("최근 3년", "20일선"), not a value.
PERIOD_NUMBER = re.compile(r"(?<![A-Za-z_\d.])-?\d+(?:\.\d+)?(?=\s*(년|일))")
TARGET_KO = {v: k for k, v in ROLE_KO.items() if k in OPINION_ROLES}  # "기술" -> "technical"
# ASCII boundaries: Korean letters are word characters to \b, so "barrier_up_pct가" needs them
VARIABLE_NAME = re.compile(
    r"(?<![A-Za-z0-9_])[A-Za-z]+(?:_[A-Za-z0-9]+)+(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_.])[a-z]+\.[a-z_]+(?![A-Za-z0-9_])"
)
BACKTEST_TERMS = ("백테스트", "재현율", "적중률", "정밀도", "경보율")
TITLES = {
    "technical": "기술 분석가",
    "quant": "퀀트 분석가",
    "regime": "국면 분석가",
    "critic": "비판자",
    "summary": "요약자",
}
# Addendum 3: the sentence frame given to the critique and the answer, with the two examples.
FRAME_RULE = (
    "방향 단어(반등, 조정, 상승, 하락 등)는 신호나 해석의 신뢰도를 평가하는 "
    "문장에서만 쓴다. 이 틀로 쓴다: " + " / ".join(f'"{x}"' for x in FRAME_EXAMPLES)
)
MANDATES = {
    "technical": "입력 technical의 E밴드 위치, RSI와 Signal, 스토캐스틱, 20일선 방향을 근거로 "
    "오늘 지표 상태의 통상 해석을 1~2개 말한다. 20일선 산술에 phrase가 있으면 인용해도 되고 "
    "인용하지 않아도 된다(인용할 때만 작은따옴표로 감싸 그대로 쓴다). 이 역할만 인용할 수 있다.",
    "quant": "입력 quant의 경보 단계, 3일 기준 폭, 다음 거래일 ±5% 이상 빈도가 오늘 무엇을 "
    "뜻하는지 변동성 관점에서 말한다.",
    "regime": "입력 regime의 SOXX·QQQ·SPY 200일선 대비 위치, VIX 수준·순위, 국면 이름 가운데 "
    "2가지 이상을 근거로 오늘 SOXL이 시장 맥락에서 어디에 있는지 말한다(200일선은 200일 "
    "이동평균선이라고 써도 된다). RSI·스토캐스틱·E밴드·20일 이동평균 같은 기술 지표는 쓰지 않는다.",
    "critic": "아래 의견 가운데 하나를 골라, 오늘 맥락(예: 고변동 하락 추세, 큰 기준 폭)에서 그 "
    "해석이 신호로서 얼마나 믿을 만한지 평가한다. 숫자를 되풀이하는 것만으로는 비판이 아니다. "
    + FRAME_RULE,
    "answer": "비판자가 너의 의견에 반론했다. 그 반론을 받아들이거나 이유를 들어 반박한다. "
    + ANSWER_RULE
    + " "
    + FRAME_RULE,
    "summary": "의견, 비판, 답변을 모두 반영해 오늘 상태와 조건형 관전 포인트(예: E밴드 하단을 "
    "되찾는지)를 말한다. 비판·답변 문장을 그대로 옮기지 말고 한 문장으로 종합한다. 방향 단어(반등, "
    '조정 등)는 통상 해석 형태나, 신호·해석의 신뢰도를 평가하는 문장("~를 반등 신호로 보기 '
    '어렵습니다")에서만 쓴다. 20일선은 지금 방향(예: 하락 중)이나 관전 포인트로 말할 수 있고 '
    "가정 경로 문구(phrase)는 인용하지 않는다. 앞날을 예측하지 않는다.",
}
RULES = """규칙:
- 모든 문장은 ~습니다/~입니다 체로 쓴다.
- 입력의 숫자만 쓴다. 입력에 없는 숫자를 만들지 않는다. 뉴스·웹·도구를 쓰지 않는다.
- 메시지 위쪽에 이미 있는 숫자를 다시 나열하지 않는다(한 답에 숫자 2개 이하). 숫자의 의미를 말한다.
- 입력 항목은 "name"의 한국어 이름으로 말한다. 변수명(밑줄이나 점이 들어간 영문 이름)은 쓰지 않는다.
- 경보 단계는 입력의 stage(한국어) 그대로다. 단계를 바꾸거나 다른 단계 이름을 쓰지 않는다.
- 영어 단계 이름(NORMAL, WATCH, WARNING, HIGH ALERT, ABSTAIN)은 쓰지 않는다.
- 백테스트 성적(적중률·재현율·경보율 등) 얘기는 하지 않는다.
- 과매수·과매도는 RSI·스토캐스틱 상태의 이름으로 그대로 쓸 수 있다(예: "RSI는 과매도 구간입니다").
  같은 문장에서 앞날을 말하지 않는다.
- 보조지표 상태의 통상 해석은 말해도 된다. 반등·조정·상승 신호·하락 신호 같은 말은
  "통상 ~로 봅니다", "통상 ~로 해석합니다", "통상 ~신호로 여겨집니다" 형태로만 쓴다.
  비판·답변·요약은 방향 단어를 신호나 해석의 신뢰도를 평가하는 문장("~를 반등 신호로 보기
  어렵습니다")에서도 쓸 수 있다.
- {cross}
- 앞날을 단정하거나 예측하지 않는다("오를 것이다", "가능성이 높다", "예상된다" 금지). 확률·목표가를
  말하지 않고 매매를 권하지 않는다(위험 관리·전략·대응·비중·진입·청산·손절·매수·매도 같은 말을 쓰지
  않는다). 상승·하락 비율은 과거 빈도일 뿐 예측이 아니다.
- 20일선 산술은 가격이 변하지 않는다는 가정의 계산이다. 가격 방향 예측으로 바꿔 말하지 않는다.
  20일선의 지금 방향(입력 direction, 예: "20일선은 하락 중입니다")은 어느 역할이든 말할 수 있다.
  전환 시점·전환 여부는 phrase로만 말하고(phrase는 전환이 계산될 때만 입력에 있다), phrase는
  기술 역할만 작은따옴표로 감싸 그대로 인용할 수 있다. 인용은 의무가 아니다.
- 약세·강세·하방 압력·상방 압력은 지금 상태를 말하는 문장(~입니다, ~있습니다)에서 그대로 쓸 수
  있다. 같은 문장에서 앞날을 말하지 않는다("이어질", "지속될" 등 금지).
- {limit}"""
FORMATS = {
    "opinion": '{"stage": "<입력 stage 그대로>", "opinion": "<한국어>"}',
    "critic": '{"stage": "<입력 stage 그대로>", "target": "<기술|퀀트|국면 가운데 하나>", '
    '"opinion": "<한국어>"}',
    "answer": '{"stage": "<입력 stage 그대로>", "opinion": "<한국어>"}',
    "summary": '{"stage": "<입력 stage 그대로>", "opinion": "<한국어>"}',
}


class Capped(RuntimeError):
    """The run's Gemini request cap is reached (decision record 35): the remaining rounds are
    skipped and what passed is kept."""


CAP_ERRORS = (Capped, gemini.GeminiBudget)


class Violation(ValueError):
    pass


def _numbers(obj, out=None) -> set[float]:
    out = set() if out is None else out
    if isinstance(obj, dict):
        for v in obj.values():
            _numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _numbers(v, out)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out.add(float(obj))
    elif isinstance(obj, str):
        for m in re.findall(r"-?\d+(?:\.\d+)?", obj):
            out.add(float(m))
    return out


def allowed_numbers(facts: dict) -> set[float]:
    vals = _numbers(facts)
    out = set(STRUCTURAL_INTEGERS)
    for v in vals:
        for x in (v, v * 100):
            out |= {round(x, 0), round(x, 1), round(x, 2), round(x, 3), round(x, 4)}
    return {abs(v) for v in out}


def value_numbers(facts: dict) -> set[float]:
    """The input's values (not its names or structural integers), with the roundings a reply may
    use: these are the numbers a reply 'repeats' (decision record 33)."""
    vals = set()
    for group in ("technical", "quant", "regime", "swing"):  # swing: decision record 37
        for x in facts.get(group) or []:
            for k in ("value", "flip_days"):
                v = x.get(k)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals.add(float(v))
    out = set()
    for v in vals:
        for x in (v, v * 100):
            out |= {round(x, 0), round(x, 1), round(x, 2), round(x, 3), round(x, 4)}
    return {abs(v) for v in out}


def arith_phrase(facts: dict) -> tuple[str | None, str | None]:
    """The 20-day line arithmetic's verbatim phrase and direction from the input (record 32)."""
    for x in facts.get("technical") or []:
        if x.get("name") == ARITH_NAME:
            return x.get("phrase"), x.get("direction")
    return None, None


def split_sentences(text: str) -> list[str]:
    return [x for x in re.split(r"(?<=[.!?。])\s+", text.strip()) if x.strip()]


def check_v6(
    text: str,
    facts: dict,
    kind: str,
    role: str | None = None,
    opinions: dict | None = None,
    target: str | None = None,
) -> list[str]:
    """The live-v6..v8 checks (decision record 33 and its addenda 2-3); every one only adds a
    reason to refuse, except the addendum-3 frame: in a critique or answer a direction word may
    stand in a sentence that judges a signal or interpretation with a fixed evaluative phrase.
    ``role`` is the speaking role (opinion roles, "critic", "summary"). ``opinions`` and ``target``
    are accepted for the call signature of addendum 2 and no longer change the outcome."""
    errs = []
    phrase, direction = arith_phrase(facts)
    bare = text.replace(phrase, " ") if phrase else text
    technical = kind == "opinion" and role == "technical"
    if phrase and role is not None and not technical and (phrase in text or "그대로면" in text):
        errs.append("20-day line phrase quoted outside the technical opinion (addendum 2)")
    elif phrase and "그대로면" in text:  # addendum 3: exactly the input phrase, in single quotes
        for q in QUOTED.findall(text):
            if "그대로면" in q and q != phrase:
                errs.append(f"quoted 20-day line phrase {q!r} differs from the input phrase")
        if "그대로면" in QUOTED.sub(" ", text):
            errs.append("20-day line phrase changed or not in single quotes (quote it exactly)")
    critique = kind in ("critic", "answer")
    for sent in split_sentences(bare):
        words = [w for w in INTERPRETATION_WORDS if w in sent]
        line = any(m in sent for m in ARITH_MENTIONS)  # the line's own state (35 addendum 3)
        if critique and not line:
            named = sent
            for n in NAME_PHRASES:
                named = named.replace(n, " ")
            words += [w for w in DIRECTION_WORDS_CA if w in named and w not in words]
        usual = "통상" in sent and (USUAL_FORM.search(sent) or "해석" in sent)
        framed = (  # summary too since 35 addendum 2
            (critique or kind == "summary")
            and ("신호" in sent or "해석" in sent)
            and any(e in sent for e in FRAME_EVAL)
        )
        if words and not usual and not framed:
            if critique:
                errs.append(
                    f"usual interpretation or frame: {words[0]!r} in a critique / answer only in "
                    "a sentence judging a signal or interpretation (신호/해석 + an evaluative "
                    "phrase such as '보기 어렵습니다')"
                )
            elif kind == "summary":
                errs.append(
                    f"usual interpretation or frame: {words[0]!r} in a summary needs '통상' and a "
                    "'~로 본다 / 해석한다' form, or a sentence judging a signal or interpretation "
                    "(신호/해석 + an evaluative phrase such as '보기 어렵습니다')"
                )
            else:
                errs.append(
                    f"usual interpretation: {words[0]!r} needs '통상' and a '~로 본다 / 해석한다 "
                    "/ 여겨진다' form"
                )
        if any(m in sent for m in ARITH_MENTIONS):
            rest = sent.replace(direction, " ") if direction else sent
            rest = ARITH_WATCH.sub(" ", rest)
            for m in ARITH_MENTIONS:
                rest = rest.replace(m, " ")
            hit = [w for w in ARITH_PARAPHRASE if w in rest]
            if hit:
                errs.append(
                    f"20-day line arithmetic paraphrased ({hit[0]!r}); quote the phrase verbatim"
                )
    if kind == "opinion" and role == "regime":
        errs += regime_focus(text, facts)
    for sent in split_sentences(bare):  # decision record 35
        defined = [w for w in DEFINITION_WORDS if w in sent]
        future = [t for t in (*PREDICTION_TERMS, *DEFINITION_PREDICTION) if t in sent]
        if defined and future:
            errs.append(f"{defined[0]!r} with a prediction form {future[0]!r} in one sentence")
        state = [w for w in STATE_WORDS if w in sent]  # 35 addendum 3
        if state:
            ahead = [
                t
                for t in (*PREDICTION_TERMS, *DEFINITION_PREDICTION, *STATE_PREDICTION)
                if t in sent
            ]
            usual = "통상" in sent and (USUAL_FORM.search(sent) or "해석" in sent)
            framed = (
                kind in ("critic", "answer", "summary")
                and ("신호" in sent or "해석" in sent)
                and any(e in sent for e in FRAME_EVAL)
            )
            if ahead:
                errs.append(f"present-state word {state[0]!r} with a prediction form {ahead[0]!r}")
            elif not STATE_FORM.search(sent) and not usual and not framed:
                errs.append(
                    f"present-state word {state[0]!r} only in a sentence describing the present "
                    "('~입니다' / '~있습니다') or in the usual form"
                )
    facts_text = json.dumps(facts, ensure_ascii=False).lower()
    for name in FOREIGN_INDICATORS:
        if name.lower() in text.lower() and name.lower() not in facts_text:
            errs.append(
                f"indicator {name!r} is not in the input (stochastic cross: '%K의 %D 상향 교차')"
            )
    for t in PREDICTION_TERMS:
        if t in bare:
            errs.append(f"prediction, probability or target term {t!r}")
    advice = bare
    for x in ADVICE_EXCEPTIONS:
        advice = advice.replace(x, " ")
    for t in ADVICE_TERMS:
        if t in advice:
            errs.append(f"trade advice term {t!r}")
    values = value_numbers(facts)
    no_period = PERIOD_NUMBER.sub(" ", bare)
    if facts.get("swing_verdict"):  # the quoted verdict ("2/3 충족") is a label, not two values
        no_period = no_period.replace(facts["swing_verdict"], " ")
    n = sum(1 for m in NUMBER.findall(no_period) if abs(float(m)) in values)
    if n > MAX_VALUES:
        errs.append(f"too many numbers: {n} input values (limit {MAX_VALUES}; say what they mean)")
    if kind == "critic" and not any(t in text for t in REASON_TERMS):
        errs.append("critique without a reason (numbers only)")
    if kind == "summary" and not WATCH_POINT.search(text):
        errs.append("summary without a conditional watch point (e.g. '…를 되찾는지')")
    return errs


def input_items(text: str) -> list[str]:
    """The input items a reply names, by the fixed spellings (decision record 35 addendum 2)."""
    rest, found = text, []
    for key, spellings in INPUT_ITEM_TERMS:
        for sp in spellings:
            if sp in rest:
                if key not in found:
                    found.append(key)
                rest = rest.replace(sp, " ")
    return found


def answer_novelty(text: str, critique: str) -> dict:
    """How far an answer repeats the critique it answers (35 addendum 2): the character 3-gram
    similarity and the input items it names that the critique did not."""
    said = set(input_items(critique))
    return {
        "similarity": round(repetition.jaccard(text, critique), 3),
        "new_items": [x for x in input_items(text) if x not in said],
    }


def answer_errors(info: dict) -> list[str]:
    errs = []
    if info["similarity"] >= ANSWER_SIMILARITY_MAX:
        errs.append(
            f"answer repeats the critique (3-gram similarity {info['similarity']} >= "
            f"{ANSWER_SIMILARITY_MAX})"
        )
    if not info["new_items"]:
        errs.append("answer names no input item the critique did not (bring a new one)")
    return errs


def regime_focus(text: str, facts: dict) -> list[str]:
    """Addendum 2: the regime opinion rests on at least two of the 200-day line positions, VIX and
    the regime name, and names no item of the technical group."""
    errs = []
    names = [x.get("name", "") for x in facts.get("technical") or []]
    plain = text
    for t in REGIME_MA_TERMS:  # 35 addendum 3: the 200-day line is a regime input
        plain = plain.replace(t, " ")
    used = [t for t in TECHNICAL_TERMS if t in plain and any(t in n for n in names)]
    if used:
        errs.append(f"technical indicator {used[0]!r} in the regime opinion (use market context)")
    regime_value = next(
        (str(x.get("value")) for x in facts.get("regime") or [] if x.get("name") == "국면"), ""
    )
    parts = [p.strip() for p in regime_value.split("·") if p.strip()]
    kinds = [
        any(m in text for m in ("SOXX", "QQQ", "SPY", *REGIME_MA_TERMS)),
        "VIX" in text,
        "국면" in text or any(p in text for p in parts),
    ]
    if sum(kinds) < 2:
        errs.append(
            "regime opinion needs two of: SOXX/QQQ/SPY vs the 200-day line, VIX, the regime name"
        )
    return errs


def round_limit(kind: str, used: int, remaining: int) -> int:
    """Characters this round may use: its own cap, within the 600 budget while 80 stays reserved
    for each later round (decision record 33)."""
    return max(0, min(MAX_CHARS[kind], MAX_TOTAL_CHARS - used - MIN_CHARS_RESERVED * remaining))


def sentences(text: str) -> int:
    """Sentences: pieces ending in . ! ? followed by a space or the end (56.2 is one number)."""
    parts = [x for x in re.split(r"(?<=[.!?。])\s+", text.strip()) if x.strip()]
    return len(parts)


def check_reply(
    data: dict,
    facts: dict,
    allowed: set[float],
    kind: str = "opinion",
    targets: tuple[str, ...] = (),
    limit: int | None = None,
    role: str | None = None,
    opinions: dict | None = None,
    critique: str | None = None,
) -> list[str]:
    stage = facts["stage"]  # Korean
    errs = []
    if data.get("stage") != stage:
        errs.append(f"stage {data.get('stage')!r} differs from the T7 stage {stage!r}")
    text = str(data.get("opinion", ""))
    if not text.strip():
        errs.append("empty opinion")
    for s in STAGES:  # every English stage name, today's included; ASCII boundaries, so a name
        # glued to Korean ("NORMAL이다") is caught too (record 29: \b missed it before)
        if re.search(rf"(?<![A-Za-z]){re.escape(s)}(?![A-Za-z])", text, flags=re.I):
            errs.append(f"English stage name {s!r}")
    rest = text.replace(stage, " ")
    for ko in sorted(set(STAGE_KO.values()) - {stage}, key=len, reverse=True):
        if re.search(rf"{re.escape(ko)}\s*단계", rest):
            errs.append(f"names another stage {ko!r}")
            rest = rest.replace(ko, " ")
    for m in VARIABLE_NAME.findall(text):
        errs.append(f"variable name {m!r} (use the item's Korean name)")
    for term in BACKTEST_TERMS:
        if term in text:
            errs.append(f"backtest record {term!r} (not in the input)")
    for claim in DIRECTION_CLAIMS:
        if claim in text:
            errs.append(f"direction claim {claim.strip()!r} (frequencies are not a forecast)")
    for m in NUMBER.findall(text):
        v = abs(float(m))
        if v not in allowed and round(v, 2) not in allowed:
            errs.append(f"number {m} is not in the input")
    errs += check_v6(text, facts, kind, role, opinions, data.get("target"))
    if kind == "answer" and critique:  # decision record 35 addendum 2
        errs += answer_errors(answer_novelty(text, critique))
    limit = MAX_CHARS[kind] if limit is None else limit
    if len(text) > limit:
        errs.append(f"too long: {len(text)} characters (limit {limit})")
    if sentences(text) > MAX_SENTENCES:
        errs.append(f"too many sentences: {sentences(text)} (limit {MAX_SENTENCES})")
    if kind == "critic" and data.get("target") not in targets:
        errs.append(f"target {data.get('target')!r} is not one of the opinions {list(targets)}")
    return errs


def prompt(
    kind: str, role: str, facts_json: str, context: str = "", chars: int | None = None
) -> str:
    mandate = MANDATES["answer" if kind == "answer" else role]
    limit = (
        f"{MAX_SENTENCES}문장 이하, {MAX_CHARS[kind] if chars is None else chars}자 이하로 쓴다. "
        f"답은 JSON 하나만: {FORMATS[kind]}"
    )
    head = (
        f"역할: {TITLES[role]}\n임무: {mandate}\n\n{RULES.format(limit=limit, cross=CROSS_RULE)}\n"
    )
    body = f"\n입력 JSON:\n{facts_json}\n"
    if context:
        body += f"\n토론:\n{context}\n"
    return (head + body)[: MAX_INPUT_CHARS + len(head)]


def run(facts: dict, env=None, generate=None) -> dict:
    """Returns {"valid", "opinions", "critique", "answer", "summary", "excluded", "role_valid",
    "rounds", "calls", "gemini", ...}; ``facts`` is the live-v5 input (``llminput.build``).
    Without ``generate`` one ``gemini.Client`` serves the whole run (pacing and the 429 budget,
    decision record 34)."""
    if generate is None:
        generate = gemini.Client(env)
    stats = getattr(generate, "stats", None)

    def requests_used() -> int:  # HTTP requests (a client), else calls (a plain function)
        return stats()["requests"] if stats else calls

    facts_json = json.dumps(facts, ensure_ascii=False)
    if len(facts_json) > MAX_INPUT_CHARS:
        return {"valid": False, "rounds": [], "summary": None, "reason": "input too large"}
    allowed = allowed_numbers(facts)
    rounds, calls = [], 0

    def call(round_no, role, kind, context, attempt, targets, chars) -> tuple[dict | None, list]:
        # opinions passed so far, by Korean role name: what a critique / answer may address (v7)
        opinions = {ROLE_KO[r]: o for r, o in ops.items()}
        nonlocal calls
        p = prompt(kind, role, facts_json, context, chars)
        tokens = MAX_OUTPUT_TOKENS
        for retry in range(1 + TRUNCATION_RETRIES):
            if calls >= MAX_CALLS:
                raise Violation("call limit reached")
            if requests_used() >= gemini.REQUEST_CAP:  # decision record 35
                raise Capped(f"Gemini request cap {gemini.REQUEST_CAP} reached")
            calls += 1
            t0 = time.time()
            raw, usage = generate(p, tokens, env)
            rec = {
                "round": round_no,
                "role": role,
                "kind": kind,
                "attempt": attempt,
                "truncation_retry": retry,
                "max_output_tokens": tokens,
                "prompt_version": PROMPT_VERSION,
                "prompt_sha256": sha256_text(p),
                "reply": raw,
                "usage": usage,
                "seconds": round(time.time() - t0, 2),
            }
            if (usage or {}).get("finish_reason") == TRUNCATED:
                rec["truncated"] = True
                rec["errors"] = [f"truncated: finish_reason {TRUNCATED} at {tokens} tokens"]
                rounds.append(rec)
                tokens *= 2
                continue
            try:
                data = Debate.extract_json(raw)
            except (ValueError, json.JSONDecodeError) as e:
                rec["errors"] = [f"unparseable reply: {e}"]
                rounds.append(rec)
                return None, rec["errors"]
            rec["parsed"] = data
            rec["char_limit"] = chars
            crit_text = critique["text"] if kind == "answer" and critique else None
            rec["errors"] = check_reply(
                data,
                facts,
                allowed,
                kind,
                targets,
                chars,
                role=role,
                opinions=opinions,
                critique=crit_text,
            )
            if crit_text:
                rec["answer_novelty"] = answer_novelty(str(data.get("opinion", "")), crit_text)
            rounds.append(rec)
            return (None if rec["errors"] else data), rec["errors"]
        return None, rounds[-1]["errors"]

    def ask(round_no, role, kind, context="", targets=(), remaining=0) -> dict:
        chars = round_limit(kind, used(), remaining)
        data, errs = call(round_no, role, kind, context, 1, targets, chars)
        if data is None:  # one more time, with the violation stated
            fix = "\n\n직전 답이 규칙을 어겼다: " + "; ".join(errs)[:500]
            m = next((TOO_LONG.search(e) for e in errs if TOO_LONG.search(e)), None)
            if m:  # 35 addendum 3: say by how much
                n, lim = int(m.group(1)), int(m.group(2))
                fix += f"\n글자 수를 {n - lim}자 이상 줄여 {lim}자 이하로 쓴다."
            fix += "\n규칙을 지켜 JSON 하나로 다시 답하라."
            data, errs = call(round_no, role, kind, context + fix, 2, targets, chars)
        if data is None:
            raise Violation("; ".join(errs))
        return data

    ops: dict[str, str] = {}
    excluded: dict[str, dict] = {}
    critique = answer = summary = None

    def used() -> int:  # characters of the replies that passed so far
        texts = [*ops.values(), *(x for x in (critique and critique["text"], answer) if x)]
        return sum(len(x) for x in texts)

    def exclusion(e: Exception) -> dict:
        last = rounds[-1] if rounds else {}
        why = "truncated" if last.get("truncated") else "rejected"
        return {"code": why, "reason": str(secrets.safe(e, env))[:300]}

    def lines() -> str:
        out = [f"- {ROLE_KO[r]}: {o}" for r, o in ops.items()]
        if critique:
            out.append(f"- 비판({ROLE_KO[critique['target']]} 의견에 대해): {critique['text']}")
        if answer:
            out.append(f"- 답변({ROLE_KO[critique['target']]}): {answer}")
        return "\n".join(out)

    def result(valid: bool, code: str | None, reason: str | None) -> dict:
        roles = {r: r in ops for r in OPINION_ROLES}
        roles |= {"critic": critique is not None, "answer": answer is not None}
        roles["summary"] = summary is not None
        texts = [*ops.values(), *(x for x in (critique and critique["text"], answer, summary) if x)]
        sim = (
            round(repetition.jaccard(summary, critique["text"]), 3)
            if valid and summary and critique
            else None
        )
        return {
            "valid": valid,
            "code": code,
            "rounds": rounds,
            "opinions": ops if valid else {},
            "critique": critique if valid else None,
            "answer": answer if valid else None,
            "summary": summary if valid else None,
            "excluded": excluded,
            "role_valid": roles if valid else {k: False for k in roles},
            "partial": bool(valid and any(v["code"] != "skipped" for v in excluded.values())),
            "chars": sum(len(x) for x in texts) if valid else 0,
            "reason": reason,
            "calls": calls,
            "truncated_calls": sum(1 for r in rounds if r.get("truncated")),
            "gemini": stats() if stats else None,
            "summary_critique_similarity": sim,  # descriptive only (decision record 35)
            "answer_critique_similarity": (
                round(repetition.jaccard(answer, critique["text"]), 3)
                if valid and answer and critique
                else None
            ),
        }

    capped: str | None = None

    def cap(e: Exception, rounds_left: tuple[str, ...]) -> None:
        nonlocal capped
        capped = str(secrets.safe(e, env))[:300]
        for r in rounds_left:
            excluded.setdefault(r, {"code": "capped", "reason": capped})

    try:
        for i, r in enumerate(OPINION_ROLES):  # a failing role is left out (record 28)
            try:
                later = len(OPINION_ROLES) - i - 1 + 3  # later opinions, critic, answer, summary
                ops[r] = ask(1, r, "opinion", remaining=later)["opinion"]
            except Violation as e:
                excluded[r] = exclusion(e)
            except CAP_ERRORS as e:
                cap(e, (*OPINION_ROLES[i:], "critic", "answer", "summary"))
                break
        if len(ops) < MIN_OPINIONS:
            if capped:
                return result(False, "request_cap", capped)
            why = "; ".join(f"{r}: {x['reason']}" for r, x in excluded.items())
            code = (
                "truncated"
                if all(x["code"] == "truncated" for x in excluded.values())
                else "rejected"
            )
            return result(False, code, f"fewer than {MIN_OPINIONS} opinions passed ({why})"[:300])
        targets = tuple(ROLE_KO[r] for r in ops)
        if not capped:
            try:
                c = ask(2, "critic", "critic", lines(), targets, remaining=2)
                critique = {"target": TARGET_KO[c["target"]], "text": c["opinion"]}
            except Violation as e:
                excluded["critic"] = exclusion(e)
                excluded["answer"] = {"code": "skipped", "reason": "no critique"}
            except CAP_ERRORS as e:
                cap(e, ("critic", "answer", "summary"))
        if critique and not capped:
            t = critique["target"]
            ctx = lines() + "\n위 비판은 너의 의견에 대한 것이다."
            try:
                answer = ask(3, t, "answer", ctx, remaining=1)["opinion"]
            except Violation as e:
                excluded["answer"] = exclusion(e)
            except CAP_ERRORS as e:
                cap(e, ("answer", "summary"))
        if not capped:
            try:
                summary = ask(4, "summary", "summary", lines())["opinion"]
            except Violation as e:  # decision record 35: only the summary is left out
                excluded["summary"] = exclusion(e)
                summary = None
            except CAP_ERRORS as e:
                cap(e, ("summary",))
    except gemini.GeminiQuota as e:  # a 429 given up on (decision record 34)
        return result(False, e.kind, str(secrets.safe(e, env))[:300])
    except Exception as e:  # noqa: BLE001 (any failure -> numbers only; message masked)
        return result(False, "unavailable", str(secrets.safe(e, env))[:300])
    return result(True, None, None)
