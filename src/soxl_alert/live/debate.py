"""Four-role commentary on the day's numbers (decision record 23-3; master plan section 5).

Rounds: one opinion each from Technical, Quant, Regime and Critic -> a Critic rebuttal -> one
summary. Inputs are the day's computed numbers (JSON) only; no news, web or tools. Records reuse the
Phase 4 structure (``agents.debate``: prompt SHA-256, verbatim reply, parsed JSON, errors, usage).

The LLM cannot change the T7 stage. Every reply must state the T7 stage exactly, may name no other
stage, and may write only numbers present in the input (or a small list of structural integers).
A round that still violates after one re-ask is left out (decision record 28): an opinion round
drops that role, the rebuttal drops the rebuttal; fewer than two passed opinions, a failed summary
or a failed call discards the whole commentary and the briefing goes out with the numbers only. No
failed reply is ever shown. The final stage is always the T7 value (``brief`` takes it from the
alert, never from a reply).

The LLM is never used on past dates: its training data may contain what happened after them.
"""

from __future__ import annotations

import json
import re
import time

from soxl_alert.agents.debate import Debate, sha256_text
from soxl_alert.agents.roles import ROLES
from soxl_alert.live import gemini, secrets

PROMPT_VERSION = "live-v4"  # v4: no score/thresholds, periods as values (28); v3: barrier (27)
ROUND_ASKS = 2  # a violating round is asked once more, with the violation stated (record 24-4)
ROUNDS = 6  # four opinions, one rebuttal, one summary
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
OPINION_ROLES = ("technical", "quant", "regime", "critic")
MIN_OPINIONS = 2  # fewer passed opinions -> no commentary at all (decision record 28)
TITLES = {r.id: r.title for r in ROLES}
MANDATES = {
    "technical": "E밴드(SMA20 ± 15%), RSI(14, Cutler), Signal(EMA9), Stochastic %K/%D(EMA5/EMA5), "
    "MA5/MA20의 오늘 값으로 차트 상태를 해설한다(메리츠 MTS 정의 그대로).",
    "quant": "경보 단계, 오늘 기준 폭(barrier_up_pct, barrier_down_pct)과 backtest_period 기간의 "
    "백테스트 성적(적중률·경보율·재현율)으로 오늘 경보의 의미를 해설한다.",
    "regime": "SOXL 실현변동성, VIX와 그 순위, SPY·QQQ·SOXX의 200일선 대비 위치로 시장 국면을 "
    "해설한다.",
    "critic": "다른 해석의 약점, 표본의 한계, 보정되지 않은 확률, 놓치는 큰 움직임 등 불확실성을 "
    "지적한다.",
}
RULES = """규칙:
- 아래 입력 JSON의 숫자만 쓴다. 입력에 없는 숫자를 만들지 않는다. 뉴스·웹·도구를 쓰지 않는다.
- 경보 단계는 입력의 quant.stage 그대로다. 단계를 바꾸거나 다른 단계 이름을 쓰지 않는다.
- 오늘 단계 외의 단계 이름(WATCH, WARNING, HIGH ALERT, ABSTAIN 등)은 쓰지 않는다.
- 방향(급등/급락)을 예측하지 않는다. next_day의 상승·하락 비율은 과거 빈도일 뿐 예측이 아니다.
  recent_로 시작하는 최근 3년 값도 마찬가지다.
- 매매를 권하지 않는다.
- 답은 JSON 하나만: {"stage": "<quant.stage 그대로>", "opinion": "<한국어 3문장 이내>"}"""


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


def check_reply(data: dict, facts: dict, allowed: set[float]) -> list[str]:
    stage = facts["quant"]["stage"]
    errs = []
    if data.get("stage") != stage:
        errs.append(f"stage {data.get('stage')!r} differs from the T7 stage {stage!r}")
    text = str(data.get("opinion", ""))
    if not text.strip():
        errs.append("empty opinion")
    for s in STAGES:
        if s != stage and re.search(rf"\b{re.escape(s)}\b", text):
            errs.append(f"names another stage {s!r}")
    for claim in DIRECTION_CLAIMS:
        if claim in text:
            errs.append(f"direction claim {claim.strip()!r} (frequencies are not a forecast)")
    for m in NUMBER.findall(text):
        v = abs(float(m))
        if v not in allowed and round(v, 2) not in allowed:
            errs.append(f"number {m} is not in the input")
    return errs


def prompt(role: str, facts_json: str, context: str = "") -> str:
    head = f"역할: {TITLES.get(role, role)}\n임무: {MANDATES[role]}\n\n{RULES}\n"
    body = f"\n입력 JSON:\n{facts_json}\n"
    if context:
        body += f"\n다른 역할의 의견:\n{context}\n"
    return (head + body)[: MAX_INPUT_CHARS + len(head)]


def run(facts: dict, env=None, generate=gemini.generate) -> dict:
    """Returns {"valid": bool, "rounds": [...], "summary": str|None, "reason": str|None}."""
    facts_json = json.dumps(facts, ensure_ascii=False, sort_keys=True)
    if len(facts_json) > MAX_INPUT_CHARS:
        return {"valid": False, "rounds": [], "summary": None, "reason": "input too large"}
    allowed = allowed_numbers(facts)
    rounds, calls = [], 0

    def call(round_no: int, role: str, context: str, attempt: int) -> tuple[dict | None, list]:
        nonlocal calls
        p = prompt(role, facts_json, context)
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
            rec["errors"] = check_reply(data, facts, allowed)
            rounds.append(rec)
            return (None if rec["errors"] else data), rec["errors"]
        return None, rounds[-1]["errors"]

    def ask(round_no: int, role: str, context: str = "") -> dict:
        data, errs = call(round_no, role, context, 1)
        if data is None:  # one more time, with the violation stated
            fix = (
                "\n\n직전 답이 규칙을 어겼다: "
                + "; ".join(errs)[:500]
                + "\n규칙을 지켜 JSON 하나로 다시 답하라."
            )
            data, errs = call(round_no, role, context + fix, 2)
        if data is None:
            raise Violation("; ".join(errs))
        return data

    ops: dict[str, str] = {}
    excluded: dict[str, dict] = {}

    def exclusion(e: Exception) -> dict:
        last = rounds[-1] if rounds else {}
        why = "truncated" if last.get("truncated") else "rejected"
        return {"code": why, "reason": str(secrets.safe(e, env))[:300]}

    def result(valid: bool, code: str | None, reason: str | None, **extra) -> dict:
        roles = {r: r in ops for r in OPINION_ROLES}
        roles["rebuttal"] = extra.get("rebuttal") is not None
        roles["summary"] = extra.get("summary") is not None
        return {
            "valid": valid,
            "code": code,
            "rounds": rounds,
            "opinions": ops if valid else {},
            "excluded": excluded,
            "role_valid": roles if valid else {k: False for k in roles},
            "partial": bool(valid and excluded),
            "rebuttal": extra.get("rebuttal") if valid else None,
            "summary": extra.get("summary") if valid else None,
            "reason": reason,
            "calls": calls,
            "truncated_calls": sum(1 for r in rounds if r.get("truncated")),
        }

    try:
        for r in OPINION_ROLES:  # a role that fails after its re-ask is left out (record 28)
            try:
                ops[r] = ask(1, r)["opinion"]
            except Violation as e:
                excluded[r] = exclusion(e)
        if len(ops) < MIN_OPINIONS:
            why = "; ".join(f"{r}: {x['reason']}" for r, x in excluded.items())
            code = (
                "truncated"
                if all(x["code"] == "truncated" for x in excluded.values())
                else ("rejected")
            )
            return result(False, code, f"fewer than {MIN_OPINIONS} opinions passed ({why})"[:300])
        ctx = "\n".join(f"- {TITLES[r]}: {o}" for r, o in ops.items() if r != "critic")
        rebut = None
        try:
            rebut = ask(2, "critic", ctx + "\n위 의견들에 반론하라.")["opinion"]
        except Violation as e:
            excluded["rebuttal"] = exclusion(e)
        allctx = "\n".join(f"- {TITLES[r]}: {o}" for r, o in ops.items())
        if rebut is not None:
            allctx += f"\n- Critic 반박: {rebut}"
        try:
            summary = ask(3, "critic", allctx + "\n모두를 3문장 이내로 공정하게 요약하라.")[
                "opinion"
            ]
        except Violation as e:  # the summary must pass, or the whole commentary goes
            x = exclusion(e)
            return result(False, x["code"], x["reason"])
    except Exception as e:  # noqa: BLE001 (any failure -> numbers only; message masked)
        return result(False, "unavailable", str(secrets.safe(e, env))[:300])
    return result(True, None, None, rebuttal=rebut, summary=summary)
