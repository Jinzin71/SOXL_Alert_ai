"""Repetition monitor (decision record 29): how much today's summary repeats the recent ones.

Character 3-gram Jaccard similarity (spaces and punctuation removed) between today's summary and
each of the last ``WINDOW`` briefed summaries. Descriptive only: never used for a stage, a send or
the commentary's validity.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

WINDOW = 5
N = 3
METHOD = f"문자 {N}-gram 자카드 유사도(공백·문장부호 제외), 최근 {WINDOW}개 brief 요약과 비교"


def grams(text: str, n: int = N) -> set[str]:
    s = re.sub(r"[\s\W_]+", "", text or "")
    return {s[i : i + n] for i in range(max(len(s) - n + 1, 0))}


def jaccard(a: str, b: str) -> float:
    ga, gb = grams(a), grams(b)
    return len(ga & gb) / len(ga | gb) if ga and gb else 0.0


def recent_summaries(entries: list[dict], briefs_dir: Path, before: str) -> list[tuple[str, str]]:
    """(date, summary) of the last WINDOW briefs before ``before``: from the brief line's
    ``commentary_summary_text``, else from that day's brief JSON."""
    out = []
    for e in sorted((e for e in entries if e["kind"] == "brief"), key=lambda e: e["date"]):
        if e["date"] >= before:
            continue
        text = e.get("commentary_summary_text")
        if text is None:
            p = Path(briefs_dir) / f"{e['date']}.json"
            if p.exists():
                try:
                    text = (json.loads(p.read_text(encoding="utf-8")).get("commentary") or {}).get(
                        "summary"
                    )
                except (ValueError, OSError):
                    text = None
        if text:
            out.append((e["date"], text))
    return out[-WINDOW:]


def measure(summary: str | None, previous: list[tuple[str, str]]) -> dict:
    sims = [{"date": d, "similarity": round(jaccard(summary, t), 3)} for d, t in previous]
    vals = [x["similarity"] for x in sims]
    return {
        "method": METHOD,
        "compared": sims,
        "mean": round(sum(vals) / len(vals), 3) if vals and summary else None,
        "max": max(vals) if vals and summary else None,
        "note": "판정에 쓰지 않는 서술용 값",
    }
