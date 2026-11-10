"""Commentary on the day's numbers (decision records 23-3, 28, 29; master plan section 5).

Rounds (live-v5): opinions from Technical, Quant and Regime -> a Critic picks the weakest of the
passed opinions and argues against it -> the named role answers -> a summary of the day's state.
Inputs are the day's numbers in a human-readable form (``llminput``) only; no news, web or tools.
Records reuse the Phase 4 structure (prompt SHA-256, verbatim reply, parsed JSON, errors, usage).

The LLM cannot change the T7 stage. Every reply must state today's Korean stage exactly, may name
no English stage and no other stage, may write only numbers present in the input (or a small list
of structural integers), no variable names, no backtest-record talk, no future direction, and must
keep to its length. A round that still fails after one re-ask is left out (decision record 28):
an opinion drops that role; a failed critique drops the critique and the answer; an answer whose
role is gone is skipped. Fewer than two passed opinions, a failed summary or a failed call discards
the whole commentary. No failed reply is ever shown. The final stage is always the T7 value.

The LLM is never used on past dates: its training data may contain what happened after them.
"""

from __future__ import annotations

import json
import re
import time

from soxl_alert.agents.debate import Debate, sha256_text
from soxl_alert.live import gemini, secrets
from soxl_alert.live.llminput import ROLE_KO, STAGE_KO

PROMPT_VERSION = "live-v5"  # v5: readable input, debate, length (29); v4: no score (28)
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
# Characters per reply (decision record 29): 3 x 120 + 3 x 80 = 600 for the whole commentary.
MAX_CHARS = {"opinion": 120, "critic": 80, "answer": 80, "summary": 80}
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
MANDATES = {
    "technical": "입력 technical의 오늘 지표 상태(종가와 E밴드 상·하단의 위치, RSI와 Signal, "
    "스토캐스틱)가 무엇을 뜻하는지 말한다.",
    "quant": "입력 quant의 오늘 경보 단계, 3일 기준 폭, 다음 거래일 ±5% 이상 빈도(과거와 최근 "
    "3년)가 무엇을 뜻하는지 말한다.",
    "regime": "입력 regime의 변동성, VIX와 그 1년 순위, SPY·QQQ·SOXX의 200일선 대비 위치로 "
    "시장 상태를 말한다.",
    "critic": "아래 의견 가운데 오늘 데이터로 보아 가장 약한 해석 하나를 골라 반론한다. 백테스트 "
    "성적 같은 일반론이 아니라 오늘 입력의 숫자로 반론한다.",
    "answer": "비판자가 너의 의견에 반론했다. 오늘 입력의 숫자로 그 반론에 답한다.",
    "summary": "의견, 비판, 답변을 모두 반영해 오늘 상태를 정리한다. 앞날의 방향은 말하지 않는다.",
}
RULES = """규칙:
- 입력의 숫자만 쓴다. 입력에 없는 숫자를 만들지 않는다. 뉴스·웹·도구를 쓰지 않는다.
- 입력 항목은 "name"의 한국어 이름으로 말한다. 변수명(밑줄이나 점이 들어간 영문 이름)은 쓰지 않는다.
- 경보 단계는 입력의 stage(한국어) 그대로다. 단계를 바꾸거나 다른 단계 이름을 쓰지 않는다.
- 영어 단계 이름(NORMAL, WATCH, WARNING, HIGH ALERT, ABSTAIN)은 쓰지 않는다.
- 백테스트 성적(적중률·재현율·경보율 등) 얘기는 하지 않는다.
- 방향(급등/급락)을 예측하지 않는다. 상승·하락 비율은 과거 빈도일 뿐 예측이 아니다.
- 매매를 권하지 않는다.
- {limit}"""
FORMATS = {
    "opinion": '{"stage": "<입력 stage 그대로>", "opinion": "<한국어>"}',
    "critic": '{"stage": "<입력 stage 그대로>", "target": "<기술|퀀트|국면 가운데 하나>", '
    '"opinion": "<한국어>"}',
    "answer": '{"stage": "<입력 stage 그대로>", "opinion": "<한국어>"}',
    "summary": '{"stage": "<입력 stage 그대로>", "opinion": "<한국어>"}',
}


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
    limit = MAX_CHARS[kind]
    if len(text) > limit:
        errs.append(f"too long: {len(text)} characters (limit {limit})")
    if sentences(text) > MAX_SENTENCES:
        errs.append(f"too many sentences: {sentences(text)} (limit {MAX_SENTENCES})")
    if kind == "critic" and data.get("target") not in targets:
        errs.append(f"target {data.get('target')!r} is not one of the opinions {list(targets)}")
    return errs


def prompt(kind: str, role: str, facts_json: str, context: str = "") -> str:
    mandate = MANDATES["answer" if kind == "answer" else role]
    limit = (
        f"{MAX_SENTENCES}문장 이하, {MAX_CHARS[kind]}자 이하로 쓴다. "
        f"답은 JSON 하나만: {FORMATS[kind]}"
    )
    head = f"역할: {TITLES[role]}\n임무: {mandate}\n\n{RULES.format(limit=limit)}\n"
    body = f"\n입력 JSON:\n{facts_json}\n"
    if context:
        body += f"\n토론:\n{context}\n"
    return (head + body)[: MAX_INPUT_CHARS + len(head)]


def run(facts: dict, env=None, generate=gemini.generate) -> dict:
    """Returns {"valid", "opinions", "critique", "answer", "summary", "excluded", "role_valid",
    "rounds", "calls", ...}; ``facts`` is the live-v5 input (``llminput.build``)."""
    facts_json = json.dumps(facts, ensure_ascii=False)
    if len(facts_json) > MAX_INPUT_CHARS:
        return {"valid": False, "rounds": [], "summary": None, "reason": "input too large"}
    allowed = allowed_numbers(facts)
    rounds, calls = [], 0

    def call(round_no, role, kind, context, attempt, targets) -> tuple[dict | None, list]:
        nonlocal calls
        p = prompt(kind, role, facts_json, context)
        tokens = MAX_OUTPUT_TOKENS
        for retry in range(1 + TRUNCATION_RETRIES):
            if calls >= MAX_CALLS:
                raise Violation("call limit reached")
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
            rec["errors"] = check_reply(data, facts, allowed, kind, targets)
            rounds.append(rec)
            return (None if rec["errors"] else data), rec["errors"]
        return None, rounds[-1]["errors"]

    def ask(round_no, role, kind, context="", targets=()) -> dict:
        data, errs = call(round_no, role, kind, context, 1, targets)
        if data is None:  # one more time, with the violation stated
            fix = (
                "\n\n직전 답이 규칙을 어겼다: "
                + "; ".join(errs)[:500]
                + "\n규칙을 지켜 JSON 하나로 다시 답하라."
            )
            data, errs = call(round_no, role, kind, context + fix, 2, targets)
        if data is None:
            raise Violation("; ".join(errs))
        return data

    ops: dict[str, str] = {}
    excluded: dict[str, dict] = {}
    critique = answer = summary = None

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
        }

    try:
        for r in OPINION_ROLES:  # a role that fails after its re-ask is left out (record 28)
            try:
                ops[r] = ask(1, r, "opinion")["opinion"]
            except Violation as e:
                excluded[r] = exclusion(e)
        if len(ops) < MIN_OPINIONS:
            why = "; ".join(f"{r}: {x['reason']}" for r, x in excluded.items())
            code = (
                "truncated"
                if all(x["code"] == "truncated" for x in excluded.values())
                else "rejected"
            )
            return result(False, code, f"fewer than {MIN_OPINIONS} opinions passed ({why})"[:300])
        targets = tuple(ROLE_KO[r] for r in ops)
        try:
            c = ask(2, "critic", "critic", lines(), targets)
            critique = {"target": TARGET_KO[c["target"]], "text": c["opinion"]}
        except Violation as e:
            excluded["critic"] = exclusion(e)
            excluded["answer"] = {"code": "skipped", "reason": "no critique"}
        if critique:
            t = critique["target"]
            ctx = lines() + "\n위 비판은 너의 의견에 대한 것이다."
            try:
                answer = ask(3, t, "answer", ctx)["opinion"]
            except Violation as e:
                excluded["answer"] = exclusion(e)
        try:
            summary = ask(4, "summary", "summary", lines())["opinion"]
        except Violation as e:  # the summary must pass, or the whole commentary goes
            x = exclusion(e)
            summary = None
            return result(False, x["code"], x["reason"])
    except Exception as e:  # noqa: BLE001 (any failure -> numbers only; message masked)
        return result(False, "unavailable", str(secrets.safe(e, env))[:300])
    return result(True, None, None)
