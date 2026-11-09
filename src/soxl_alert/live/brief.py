"""The daily briefing (decision record 23): live bars -> T7 frozen-card alert -> four-role
commentary -> master-plan section 9 JSON + Korean Telegram text (<= 4000 chars) -> live log.

Order of checks: data match their manifest; the as-traded close agrees with the development store
on the overlapping reference dates (else stop with a warning); a NEW final bar exists (else log
``no_data`` and send nothing). The final stage is always the T7 value from the alert.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
from pathlib import Path

from soxl_alert.alerting import tiers as TI
from soxl_alert.features.dataset import load_scenarios
from soxl_alert.live import data as D
from soxl_alert.live import debate as DB
from soxl_alert.live import guard, livelog, quant, secrets, telegram

STAGE_KO = {
    "NORMAL": "정상",
    "WATCH": "관찰",
    "WARNING": "경고",
    "HIGH ALERT": "높은 경고",
    "ABSTAIN": "판단 보류",
}


WHY_KO = {
    "rejected": "LLM 출력의 단계나 수치가 입력과 달라 버렸다",
    "unavailable": "LLM 호출 실패",
}


class OverlapMismatch(RuntimeError):
    pass


def code_commit(root: Path) -> str:
    sha = os.environ.get("GITHUB_SHA")
    if sha:
        return sha
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def message(alert: dict, facts: dict, commentary: dict) -> str:
    h = alert["horizons"]["3d"] or {}
    stage = h.get("status", "ABSTAIN")
    o = [f"[SOXL 큰 변동 경보] {alert['as_of']}", ""]
    if stage == "ABSTAIN":
        o.append(f"T7 경보 단계: ABSTAIN (판단 보류) — {h.get('reason', '')}")
    else:
        o.append(f"T7 경보 단계: {stage} ({STAGE_KO.get(stage, stage)})")
        o.append(
            f"T7 원점수 {h['raw_score']:.4f} (관찰 ≥ {alert['thresholds']['watch']:.4f}, "
            f"경고 ≥ {alert['thresholds']['warning']:.4f}, "
            f"높은 경고 ≥ {alert['thresholds']['high_alert']:.4f})"
        )
        reg = alert.get("regime") or {}
        o.append(f"국면: 변동성 {reg.get('volatility')}, 추세 {reg.get('trend')}")
    t = facts.get("technical", {}) if facts else {}
    if t:
        o.append(
            f"종가 {t['close']} ({t['change_pct_1d']:+.2f}%), E밴드 {t['e_lower']}~{t['e_upper']}, "
            f"RSI {t['rsi']} / Signal {t['rsi_signal']}, Sto %K {t['sto_k']} / %D {t['sto_d']}"
        )
    r = facts.get("regime", {}) if facts else {}
    if r.get("vix") is not None:
        o.append(f"VIX {r['vix']} (252일 순위 {r.get('vix_rank_252')})")
    o.append("")
    if commentary and commentary.get("valid"):
        o.append("4역할 해설 (LLM, 정량 결과를 바꾸지 않음)")
        for role, txt in commentary["opinions"].items():
            o.append(f"- {DB.TITLES[role].split(' - ')[-1]}: {txt}")
        o.append(f"- Critic 반박: {commentary['rebuttal']}")
        o.append(f"요약: {commentary['summary']}")
    else:
        why = WHY_KO.get((commentary or {}).get("code"), "사용하지 않음")
        o.append(f"4역할 해설 없음 (정량 결과만): {why}")
    o += ["", "알아 둘 점:"] + [f"- {n}" for n in quant.FIXED_NOTES]
    text = "\n".join(o)
    return text if len(text) <= telegram.MAX_CHARS else text[: telegram.MAX_CHARS - 1] + "…"


def run(
    root: Path,
    cfg: dict,
    now_utc: dt.datetime,
    *,
    send: bool = False,
    fetch: bool = True,
    use_llm: bool = True,
    log_path: Path | None = None,
    out_dir: Path | None = None,
    env=None,
    getter=D.http_get,
    generate=None,
    post=telegram.http_post,
) -> dict:
    root = Path(root)
    log = Path(log_path) if log_path else root / livelog.REL
    out_dir = Path(out_dir) if out_dir else log.parent / "briefs"
    try:
        with guard.live_session():
            if fetch:
                D.fetch(root, now_utc, get=getter)
            frames, manifest = D.load(root)
            ref = json.loads((root / D.REFERENCE).read_text(encoding="utf-8"))
            ov = D.overlap_check(frames["soxl"], ref)
            if not ov["ok"]:
                raise OverlapMismatch(f"live close differs from the development store: {ov}")
            as_of = frames["soxl"].index.max().date()
            expected = D.last_final_session(now_utc)
            scenarios, _ = load_scenarios(root / cfg["labels"]["scenarios_file"])
            livelog.score_pending(log, frames["soxl"], scenarios)
            dsha = D.data_sha256(manifest)
            if as_of < expected or str(as_of) in livelog.briefed_dates(log):
                reason = (
                    f"no bar for {expected} yet (latest {as_of})"
                    if as_of < expected
                    else f"no new bar since {as_of} (holiday, weekend or delay)"
                )
                livelog.append(
                    log,
                    {
                        "kind": "no_data",
                        "date": str(expected),
                        "reason": reason,
                        "data_sha256": dsha,
                    },
                )
                return {"status": "NO_DATA", "reason": reason, "sent": False}
            alert = quant.alert(root, cfg, frames, as_of)
            h = alert["horizons"]["3d"]
            facts = quant.facts(cfg, frames, as_of, alert) if h.get("status") != "ABSTAIN" else {}
        commentary = {"valid": False, "reason": "LLM disabled", "rounds": []}
        if use_llm and facts:
            kw = {"env": env} | ({"generate": generate} if generate else {})
            commentary = DB.run(facts, **kw)
        stage = h.get("status")  # always the T7 value
        if commentary.get("valid") and any(
            r.get("parsed", {}).get("stage") != stage for r in commentary["rounds"]
        ):
            commentary = {
                "valid": False,
                "reason": "stage mismatch",
                "rounds": commentary["rounds"],
            }
        text = message(alert, facts, commentary)
        out = {
            **alert,
            "commentary": commentary,
            "facts": facts,
            "overlap_check": ov,
            "data_manifest": manifest,
            "final_stage": stage,
            "message": text,
        }
        out_dir.mkdir(parents=True, exist_ok=True)
        jpath = out_dir / f"{as_of}.json"
        jpath.write_text(
            json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8"
        )
        sent = None
        if send:
            sent = telegram.send(text, env=env, post=post)
        livelog.append(
            log,
            {
                "kind": "brief",
                "date": str(as_of),
                "data_sha256": dsha,
                "t7_raw_score": h.get("raw_score"),
                "stage": stage,
                "alert": bool(h.get("alert", False)) and TI.WARNING <= _code(stage),
                "code_commit": code_commit(root),
                "message_sha256": hashlib.sha256(text.encode()).hexdigest(),
                "commentary_valid": bool(commentary.get("valid")),
                "sent": bool(sent and sent.get("ok")),
            },
        )
        return {
            "status": "BRIEFED",
            "as_of": str(as_of),
            "stage": stage,
            "json": str(jpath),
            "message": text,
            "sent": bool(sent and sent.get("ok")),
        }
    except Exception as e:  # noqa: BLE001 (logged masked, re-raised masked)
        err = secrets.safe(e, env)
        livelog.append(log, {"kind": "error", "date": str(now_utc.date()), "error": str(err)[:500]})
        raise err from None


def _code(stage: str | None) -> int:
    inv = {v: k for k, v in TI.NAMES.items()}
    return inv.get(stage, TI.ABSTAIN)


def notify_failure(run_url_hint: str, env=None, post=telegram.http_post) -> dict:
    """A short failure notice without secrets or tracebacks."""
    text = secrets.mask(f"[SOXL 브리핑 실패] 워크플로 실행이 실패했습니다. {run_url_hint}", env)
    return telegram.send(text[:300], env=env, post=post)
