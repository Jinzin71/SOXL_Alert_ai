"""Two-group cross debate (decision record 37, prompt live-v13).

Group A 추세·국면 (기술, 퀀트, 국면: the live-v12 roles and mandates) and group B 스윙 (밴드,
오실레이터, 60일선) each give their three opinions in one JSON reply. Then two cross critiques in
one reply (A picks one passed B opinion, B one passed A opinion), the two addressed roles answer in
one reply, and one conclusion gives "합의", "불일치" and a conditional "관전 포인트", one
sentence each, quoting the input's swing verdict ("n/3 충족") at least once. Five calls when
nothing fails.

Every item is checked by the live-v12 rules (``debate.check_reply``: stage, numbers, direction,
prediction, advice, variable and indicator names, the usual-interpretation form, length), plus:
group B opinions rest on their own items and on no regime input (200일선, VIX, SPY/QQQ/SOXX, the
regime name), group B answers name no regime input, any "k/3" equals the input verdict, and "이격"
is not used (the 60-day line is "중기 추세선과의 거리"). Only the items that fail are asked again,
once per call; the run stops at ``gemini.REQUEST_CAP`` requests.

Partial keep: a group with fewer than two passed opinions drops the cross debate (both critiques
need both groups); a failed critique drops its answer; a failed conclusion drops the conclusion
only; both groups under two -> no commentary. Lengths: opinion, critique and answer 90 characters,
each conclusion sentence 80, the whole commentary 950; an item may use at most
(950 - used - 40 x items of later calls) / items of its call. The stage is always the T7 value.
"""

from __future__ import annotations

import json
import re
import time

from soxl_alert.agents.debate import Debate, sha256_text
from soxl_alert.live import debate as V12
from soxl_alert.live import gemini, repetition, secrets
from soxl_alert.live.llminput import ROLE_KO

PROMPT_VERSION = "live-v13"
GROUP_A = ("technical", "quant", "regime")
GROUP_B = ("band", "oscillator", "ma60")
GROUPS = {"A": GROUP_A, "B": GROUP_B}
GROUP_KO = {"A": "추세·국면", "B": "스윙"}
ROLES = (*GROUP_A, *GROUP_B)
KO_ROLE = {ROLE_KO[r]: r for r in ROLES}
MIN_OPINIONS = 2
CAPS = {"opinion": 90, "critic": 90, "answer": 90, "conclusion": 80}
MAX_TOTAL_CHARS = 950
RESERVE = 40  # characters kept for each item of a later call
CONCLUSION = ("agree", "disagree", "watch")
CONCLUSION_KO = {"agree": "합의", "disagree": "불일치", "watch": "관전 포인트"}
CROSS = {"cross_a": ("A", "B"), "cross_b": ("B", "A")}  # key -> (speaking, addressed group)
ANSWER_OF = {"cross_a": "answer_a", "cross_b": "answer_b"}
LATER = {"A": 10, "B": 7, "cross": 5, "answer": 3, "conclusion": 0}  # items of later calls
VERDICT = re.compile(r"(\d)\s*/\s*3")
REGIME_SOURCES = (
    "200일",
    "VIX",
    "변동성지수",
    "SPY",
    "QQQ",
    "SOXX",
    "국면",
    "고변동",
    "저변동",
    "중간 변동",
    "상승 추세",
    "하락 추세",
)
OWN_ITEMS = {
    "band": ("%B", "볼린저", "밴드폭"),
    "oscillator": ("RSI", "Signal", "시그널", "스토캐스틱", "%K", "%D", "Sto", "침체권"),
    "ma60": ("중기 추세선", "60일선"),
}
TITLES = {
    "A": "추세·국면 그룹(기술·퀀트·국면 분석가)",
    "B": "스윙 그룹(밴드·오실레이터·60일선 분석가)",
    "cross": "교차 비판자(두 그룹이 서로 한 명씩)",
    "answer": "지목된 분석가",
    "conclusion": "결론 작성자",
}
B_RULE = (
    "스윙 그룹은 입력 swing과 RSI·Signal·스토캐스틱만 근거로 쓴다. 200일선·VIX·SPY·QQQ·SOXX·국면 "
    "이름은 근거로 쓰지 않는다."
)
MANDATES_B = {
    "band": "입력 swing의 볼린저 %B, 볼린저 하단·상단 대비 종가 위치(하단 이탈·복귀), 밴드폭 1년 "
    "순위 가운데 하나 이상을 근거로 오늘 밴드 상태의 통상 해석을 말한다.",
    "oscillator": "RSI 과매도 교차·Sto 침체권 교차 판정과 RSI·Signal, 스토캐스틱 %K·%D의 관계 "
    "가운데 하나 이상을 근거로 오늘 오실레이터 상태의 통상 해석을 말한다.",
    "ma60": "입력 swing의 중기 추세선(60일선) 5일 기울기와 중기 추세선과의 거리를 근거로 오늘 "
    "가격이 중기 추세선에서 어디에 있는지 말한다. '이격'이라고 쓰지 않고 '중기 추세선과의 "
    "거리'라고 쓴다.",
}
EXTRA_RULES = """- 스윙 판정은 입력 swing_verdict 문자열('{verdict}')을 그대로만 쓴다. 다시 세거나 다른 'k/3'을 쓰지 않는다.
- '익절', '저항선 매도' 같은 매매 표현을 쓰지 않는다. '이격'이라는 말을 쓰지 않는다.
- 각 항목은 {sentences}문장 이하, {chars}자 이하로 쓴다."""  # noqa: E501
CROSS_MANDATE = (
    "추세·국면 그룹(a_to_b)은 스윙 그룹의 통과 의견 하나를, 스윙 그룹(b_to_a)은 추세·국면 그룹의 "
    "통과 의견 하나를 골라, 오늘 맥락에서 그 해석이 신호로서 얼마나 믿을 만한지 평가한다. 숫자를 "
    "되풀이하는 것만으로는 비판이 아니다. " + V12.FRAME_RULE
)
ANSWER_MANDATE = (
    "아래 비판은 지목된 분석가의 의견에 대한 것이다. "
    "지목된 분석가가 각자 반론을 받아들이거나 이유를 들어 반박한다. "
    + V12.ANSWER_RULE
    + " "
    + V12.FRAME_RULE
    + " 스윙 그룹 분석가의 답에는 "
    + B_RULE
)
CONCLUSION_MANDATE = (
    "두 그룹의 의견과 교차 토론을 종합해 세 문장을 쓴다. "
    "agree: 두 그룹이 같이 보는 점. disagree: 두 그룹이 다르게 보는 점. "
    "watch: 조건형 관전 포인트(예: '볼린저 하단을 지키는지', 'E밴드 하단을 되찾는지'). "
    "스윙 판정 '{verdict}'를 세 문장 가운데 한 번 이상 그대로 인용한다. "
    "토론 문장을 그대로 옮기지 않는다. "
    "방향 단어는 통상 해석 형태나 신호·해석의 신뢰도를 평가하는 문장에서만 쓴다. "
    "20일선은 지금 방향이나 관전 포인트로만 말하고 가정 경로 문구는 인용하지 않는다. "
    "앞날을 예측하지 않는다."
)


class Capped(V12.Capped):
    pass


CAP_ERRORS = (V12.Capped, gemini.GeminiBudget)


def verdict_errors(text: str, facts: dict) -> list[str]:
    """Any 'k/3' in a reply must be the input's swing verdict."""
    v = VERDICT.search(str(facts.get("swing_verdict") or ""))
    errs = []
    for m in VERDICT.finditer(text):
        if v is None or m.group(1) != v.group(1):
            errs.append(
                f"swing verdict {m.group(0)!r} differs from the input "
                f"{facts.get('swing_verdict')!r} (quote it, do not recount)"
            )
    return errs


def swing_focus(text: str, role: str, kind: str) -> list[str]:
    """Group B rests on its own items: no regime input in an opinion or answer, and an opinion
    names at least one item of its own area."""
    errs = []
    used = [t for t in REGIME_SOURCES if t in text]
    if used:
        errs.append(f"regime input {used[0]!r} in a swing-group {kind} (use the swing items)")
    if kind == "opinion" and not any(t in text for t in OWN_ITEMS[role]):
        errs.append(
            f"{ROLE_KO[role]} opinion names none of its items ({', '.join(OWN_ITEMS[role])})"
        )
    return errs


def check_item(
    kind: str,
    role: str,
    text: str,
    stage_reply,
    facts: dict,
    allowed: set[float],
    limit: int,
    target: str | None = None,
    targets: tuple[str, ...] = (),
    critique: str | None = None,
    part: str | None = None,
) -> list[str]:
    """One item: the live-v12 checks plus the live-v13 ones."""
    data = {"stage": stage_reply, "opinion": text}
    if kind == "critic":
        data["target"] = target
    k = "summary" if kind == "conclusion" else kind
    speaker = {"critic": "critic", "conclusion": "summary"}.get(kind, role)
    errs = V12.check_reply(data, facts, allowed, k, targets, limit, speaker, critique=critique)
    if kind == "conclusion":
        if part != "watch":  # the conditional watch point is the third sentence's job
            errs = [e for e in errs if not e.startswith("summary without a conditional")]
        if V12.sentences(text) > 1:
            errs.append(f"{CONCLUSION_KO[part]}: one sentence only")
    errs += verdict_errors(text, facts)
    if "이격" in text:
        errs.append("'이격' is not used (say '중기 추세선과의 거리')")
    if role in GROUP_B and kind in ("opinion", "answer"):
        errs += swing_focus(text, role, kind)
    return errs


def budget(cap: int, used: int, later: int, n: int) -> int:
    return max(0, min(cap, (MAX_TOTAL_CHARS - used - RESERVE * later) // max(n, 1)))


def run(facts: dict, env=None, generate=None) -> dict:
    """The live-v13 commentary of ``facts`` (``llminput.build`` with the ``swing`` group)."""
    if generate is None:
        generate = gemini.Client(env)
    stats = getattr(generate, "stats", None)
    facts_json = json.dumps(facts, ensure_ascii=False)
    if len(facts_json) > V12.MAX_INPUT_CHARS:
        return {"valid": False, "rounds": [], "summary": None, "reason": "input too large"}
    allowed = V12.allowed_numbers(facts)
    verdict = facts.get("swing_verdict") or ""
    rounds: list[dict] = []
    calls = 0
    ops: dict[str, str] = {}
    critiques: dict[str, dict] = {}
    answers: dict[str, str] = {}
    conclusion: dict | None = None
    excluded: dict[str, dict] = {}
    capped: str | None = None

    def requests_used() -> int:
        return stats()["requests"] if stats else calls

    def used() -> int:
        texts = [*ops.values(), *(c["text"] for c in critiques.values()), *answers.values()]
        return sum(len(x) for x in texts)

    def head(label: str, mandate: str, fmt: str, chars: int, sentences: int) -> str:
        limit = f"답은 JSON 하나만: {fmt}"
        rules = V12.RULES.format(limit=limit, cross=V12.CROSS_RULE)
        extra = EXTRA_RULES.format(verdict=verdict, sentences=sentences, chars=chars)
        return f"역할: {TITLES[label]}\n임무:\n{mandate}\n\n{rules}\n{extra}\n"

    def send(label: str, text: str, attempt: int, keys: list[str]) -> tuple[dict | None, list]:
        nonlocal calls
        tokens = V12.MAX_OUTPUT_TOKENS
        for retry in range(1 + V12.TRUNCATION_RETRIES):
            if requests_used() >= gemini.REQUEST_CAP:
                raise Capped(f"Gemini request cap {gemini.REQUEST_CAP} reached")
            calls += 1
            t0 = time.time()
            raw, usage = generate(text, tokens, env)
            rec = {
                "round": label,
                "keys": keys,
                "attempt": attempt,
                "truncation_retry": retry,
                "max_output_tokens": tokens,
                "prompt_version": PROMPT_VERSION,
                "prompt_sha256": sha256_text(text),
                "reply": raw,
                "usage": usage,
                "seconds": round(time.time() - t0, 2),
            }
            rounds.append(rec)
            if (usage or {}).get("finish_reason") == V12.TRUNCATED:
                rec["truncated"] = True
                rec["errors"] = [f"truncated: finish_reason {V12.TRUNCATED} at {tokens} tokens"]
                tokens *= 2
                continue
            try:
                data = Debate.extract_json(raw)
            except (ValueError, json.JSONDecodeError) as e:
                rec["errors"] = [f"unparseable reply: {e}"]
                return None, rec["errors"]
            if not isinstance(data, dict):
                rec["errors"] = ["reply is not a JSON object"]
                return None, rec["errors"]
            rec["parsed"] = data
            return data, []
        return None, rounds[-1]["errors"]

    def ask(label, keys, build, parse, check) -> dict:
        """Ask ``keys`` in one call; the failing items once more. Returns the passed items;
        failures go to ``excluded``."""
        nonlocal capped
        passed: dict = {}
        pending, fix = list(keys), ""
        failed: dict[str, list] = {}
        for attempt in (1, 2):
            try:
                data, call_errs = send(label, build(pending, fix), attempt, pending)
            except CAP_ERRORS as e:
                capped = str(secrets.safe(e, env))[:300]
                for k in pending:
                    excluded[k] = {"code": "capped", "reason": capped}
                return passed
            failed = {}
            vals = {} if data is None else parse(data, pending)
            for k in pending:
                if data is None:
                    failed[k] = call_errs
                    continue
                v = vals.get(k)
                e = [f"missing item {k}"] if not v else check(k, v, data)
                if e:
                    failed[k] = e
                else:
                    passed[k] = v
            rec = rounds[-1]
            rec["item_errors"] = failed
            rec["errors"] = [f"{k}: {x}" for k, es in failed.items() for x in es]
            if not failed:
                return passed
            pending = list(failed)
            fix = (
                "\n\n직전 답에서 규칙을 어긴 항목만 다시 답하라: "
                + "; ".join(f"{k}: {'; '.join(es)}" for k, es in failed.items())[:700]
            )
            m = next(
                (V12.TOO_LONG.search(x) for es in failed.values() for x in es if "too long" in x),
                None,
            )
            if m:
                fix += f"\n글자 수를 {int(m.group(1)) - int(m.group(2))}자 이상 줄인다."
            fix += "\n규칙을 지켜 JSON 하나로, 위 항목만 다시 답하라."
        code = "truncated" if rounds and rounds[-1].get("truncated") else "rejected"
        for k, es in failed.items():
            excluded[k] = {"code": code, "reason": str(secrets.safe("; ".join(es), env))[:300]}
        return passed

    def ctx() -> str:
        out = []
        for g, roles in GROUPS.items():
            for r in roles:
                if r in ops:
                    out.append(f"- [{GROUP_KO[g]}] {ROLE_KO[r]}: {ops[r]}")
        for key, c in critiques.items():
            speak = GROUP_KO[CROSS[key][0]]
            out.append(f"- 비판({speak} → {ROLE_KO[c['target']]} 의견): {c['text']}")
            if ANSWER_OF[key] in answers:
                out.append(f"- 답변({ROLE_KO[c['target']]}): {answers[ANSWER_OF[key]]}")
        return "\n".join(out)

    def opinions_call(g: str) -> None:
        roles = GROUPS[g]
        chars = budget(CAPS["opinion"], used(), LATER[g], len(roles))

        def build(keys, fix):
            names = ", ".join(f'"{ROLE_KO[r]}": "<한국어>"' for r in keys)
            fmt = f'{{"stage": "<입력 stage 그대로>", "opinions": {{{names}}}}}'
            mand = "\n".join(
                f"- {ROLE_KO[r]}: {V12.MANDATES[r] if g == 'A' else MANDATES_B[r]}" for r in keys
            )
            if g == "B":
                mand += f"\n- 공통: {B_RULE}"
            return (
                head(g, mand, fmt, chars, V12.MAX_SENTENCES) + f"\n입력 JSON:\n{facts_json}\n" + fix
            )

        def parse(data, keys):
            got = data.get("opinions") if isinstance(data.get("opinions"), dict) else {}
            return {r: str(got.get(ROLE_KO[r]) or "").strip() for r in keys}

        def check(r, text, data):
            return check_item("opinion", r, text, data.get("stage"), facts, allowed, chars)

        ops.update(ask(g, list(roles), build, parse, check))

    def cross_call() -> None:
        chars = budget(CAPS["critic"], used(), LATER["cross"], 2)
        targets = {
            k: tuple(ROLE_KO[r] for r in GROUPS[to] if r in ops) for k, (_, to) in CROSS.items()
        }
        alias = {"cross_a": "a_to_b", "cross_b": "b_to_a"}

        def build(keys, fix):
            parts = ", ".join(
                f'"{alias[k]}": {{"target": "<{"|".join(targets[k])} 가운데 하나>", '
                f'"opinion": "<한국어>"}}'
                for k in keys
            )
            fmt = f'{{"stage": "<입력 stage 그대로>", {parts}}}'
            return (
                head("cross", CROSS_MANDATE, fmt, chars, V12.MAX_SENTENCES)
                + f"\n입력 JSON:\n{facts_json}\n\n토론:\n{ctx()}\n"
                + fix
            )

        def parse(data, keys):
            out = {}
            for k in keys:
                x = data.get(alias[k])
                if isinstance(x, dict) and x.get("opinion"):
                    out[k] = {"target": x.get("target"), "text": str(x["opinion"]).strip()}
            return out

        def check(k, item, data):
            return check_item(
                "critic",
                "critic",
                item["text"],
                data.get("stage"),
                facts,
                allowed,
                chars,
                target=item["target"],
                targets=targets[k],
            )

        got = ask("cross", list(CROSS), build, parse, check)
        for k, item in got.items():
            critiques[k] = {"target": KO_ROLE[item["target"]], "text": item["text"]}

    def answer_call() -> None:
        keys = [ANSWER_OF[k] for k in critiques]
        by_answer = {ANSWER_OF[k]: c for k, c in critiques.items()}
        chars = budget(CAPS["answer"], used(), LATER["answer"], len(keys))

        def build(ks, fix):
            names = ", ".join(f'"{ROLE_KO[by_answer[k]["target"]]}": "<한국어>"' for k in ks)
            fmt = f'{{"stage": "<입력 stage 그대로>", "answers": {{{names}}}}}'
            return (
                head("answer", ANSWER_MANDATE, fmt, chars, V12.MAX_SENTENCES)
                + f"\n입력 JSON:\n{facts_json}\n\n토론:\n{ctx()}\n"
                + fix
            )

        def parse(data, ks):
            got = data.get("answers") if isinstance(data.get("answers"), dict) else {}
            return {k: str(got.get(ROLE_KO[by_answer[k]["target"]]) or "").strip() for k in ks}

        def check(k, text, data):
            c = by_answer[k]
            return check_item(
                "answer",
                c["target"],
                text,
                data.get("stage"),
                facts,
                allowed,
                chars,
                critique=c["text"],
            )

        answers.update(ask("answer", keys, build, parse, check))

    def conclusion_call() -> dict | None:
        chars = budget(CAPS["conclusion"], used(), LATER["conclusion"], len(CONCLUSION))

        def build(keys, fix):
            fmt = (
                '{"stage": "<입력 stage 그대로>", "agree": "<한 문장>", "disagree": "<한 문장>", '
                '"watch": "<한 문장>"}'
            )
            return (
                head("conclusion", CONCLUSION_MANDATE.format(verdict=verdict), fmt, chars, 1)
                + f"\n입력 JSON:\n{facts_json}\n\n토론:\n{ctx()}\n"
                + fix
            )

        def parse(data, keys):
            parts = {p: str(data.get(p) or "").strip() for p in CONCLUSION}
            return {"conclusion": parts if all(parts.values()) else None}

        def check(k, parts, data):
            errs = []
            for p in CONCLUSION:
                errs += [
                    f"{CONCLUSION_KO[p]}: {e}"
                    for e in check_item(
                        "conclusion",
                        "summary",
                        parts[p],
                        data.get("stage"),
                        facts,
                        allowed,
                        chars,
                        part=p,
                    )
                ]
            if verdict and not any(verdict in parts[p] for p in CONCLUSION):
                errs.append(f"the conclusion does not quote the swing verdict {verdict!r}")
            return errs

        return ask("conclusion", ["conclusion"], build, parse, check).get("conclusion")

    def result(valid: bool, code: str | None, reason: str | None) -> dict:
        summary = (
            " ".join(f"{CONCLUSION_KO[p]}: {conclusion[p]}" for p in CONCLUSION)
            if conclusion
            else None
        )
        roles = {r: r in ops for r in ROLES}
        roles |= {k: k in critiques for k in CROSS}
        roles |= {ANSWER_OF[k]: ANSWER_OF[k] in answers for k in CROSS}
        roles["conclusion"] = conclusion is not None
        texts = [
            *ops.values(),
            *(c["text"] for c in critiques.values()),
            *answers.values(),
            *((conclusion or {}).values()),
        ]
        return {
            "format": "v13",
            "valid": valid,
            "code": code,
            "rounds": rounds,
            "opinions": ops if valid else {},
            "critiques": critiques if valid else {},
            "answers": answers if valid else {},
            "conclusion": conclusion if valid else None,
            "summary": summary if valid else None,
            "swing_verdict": verdict,
            "excluded": excluded,
            "role_valid": roles if valid else {k: False for k in roles},
            "partial": bool(valid and any(v["code"] != "skipped" for v in excluded.values())),
            "chars": sum(len(x) for x in texts) if valid else 0,
            "reason": reason,
            "calls": calls,
            "truncated_calls": sum(1 for r in rounds if r.get("truncated")),
            "gemini": stats() if stats else None,
            "answer_critique_similarity": {
                ANSWER_OF[k]: round(repetition.jaccard(answers[ANSWER_OF[k]], c["text"]), 3)
                for k, c in critiques.items()
                if valid and ANSWER_OF[k] in answers
            },
        }

    try:
        for g in GROUPS:
            if not capped:
                opinions_call(g)
            else:
                for r in GROUPS[g]:
                    excluded.setdefault(r, {"code": "capped", "reason": capped})
        passed = {g: sum(r in ops for r in roles) for g, roles in GROUPS.items()}
        if all(n < MIN_OPINIONS for n in passed.values()):
            if capped:
                return result(False, "request_cap", capped)
            why = "; ".join(f"{k}: {x['reason']}" for k, x in excluded.items())
            codes = {x["code"] for x in excluded.values()}
            code = "truncated" if codes == {"truncated"} else "rejected"
            return result(False, code, f"both groups under {MIN_OPINIONS} opinions ({why})"[:300])
        if all(n >= MIN_OPINIONS for n in passed.values()) and not capped:
            cross_call()
            for k in CROSS:
                if k not in critiques and k in excluded:
                    excluded[ANSWER_OF[k]] = {"code": "skipped", "reason": "no critique"}
            if critiques and not capped:
                answer_call()
            elif capped:
                for k in critiques:
                    excluded.setdefault(ANSWER_OF[k], {"code": "capped", "reason": capped})
        elif not capped:
            weak = [GROUP_KO[g] for g, n in passed.items() if n < MIN_OPINIONS]
            reason = f"{', '.join(weak)} 그룹의 통과 의견이 {MIN_OPINIONS}개 미만"
            for k in CROSS:
                excluded[k] = {"code": "skipped", "reason": reason}
                excluded[ANSWER_OF[k]] = {"code": "skipped", "reason": reason}
        if not capped:
            conclusion = conclusion_call()
        if capped:
            for k in (*CROSS, *(ANSWER_OF[k] for k in CROSS), "conclusion"):
                done = k in critiques or k in answers or (k == "conclusion" and conclusion)
                if not done:
                    excluded.setdefault(k, {"code": "capped", "reason": capped})
    except gemini.GeminiQuota as e:  # a 429 given up on (decision record 34)
        return result(False, e.kind, str(secrets.safe(e, env))[:300])
    except Exception as e:  # noqa: BLE001 (any failure -> numbers only; message masked)
        return result(False, "unavailable", str(secrets.safe(e, env))[:300])
    return result(True, None, None)
