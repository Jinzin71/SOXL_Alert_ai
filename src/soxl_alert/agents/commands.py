"""CLI handlers for the debate (``soxl-alert agents ...``)."""

from __future__ import annotations

import json
from pathlib import Path

from soxl_alert.agents.debate import Debate
from soxl_alert.agents.roles import ROLES

EXECUTION = {
    "mechanism": "Claude Code sub-agents launched by the orchestrating Claude Code session with its "
    "Agent tool (one fresh context per call, subagent_type general-purpose). No Claude API call "
    "from project code, no API key.",
    "billing": "Counts against the Claude Code session's plan usage and rate limits; no separate "
    "API charge.",
    "model": "Same model as the orchestrating session unless overridden (recorded per call).",
    "determinism": "Sub-agents have no seed or temperature control; replies are recorded verbatim "
    "with sha256, so the debate is reproducible from files, not re-runnable bit for bit.",
    "isolation": "Round 1 prompts contain only the shared briefing; round 1 calls are launched in "
    "parallel so no agent can see another's proposals. Agents are told not to use tools.",
}


def start(root: Path, cfg: dict, debate_id: str | None) -> str:
    from soxl_alert.agents.briefing import build_briefing
    from soxl_alert.features.dataset import build_dataset

    ds = build_dataset(cfg, root)
    d = Debate.create(root, build_briefing(root, ds.specs), EXECUTION, debate_id)
    for role in ROLES:
        d.prompt(1, role)
    return d.id


def prompts(root: Path, debate_id: str, round_no: int) -> list[Path]:
    d = Debate(root, debate_id)
    for role in ROLES:
        d.prompt(round_no, role)
    return [d.dir / "prompts" / f"round{round_no}_{r.id}.md" for r in ROLES]


def record(root: Path, debate_id: str, round_no: int, role: str, raw_file: Path, call: dict):
    return Debate(root, debate_id).record(
        round_no, role, raw_file.read_text(encoding="utf-8"), call
    )


def shortlist(root: Path, debate_id: str) -> dict:
    return Debate(root, debate_id).shortlist()


def adjudicate(root: Path, cfg: dict, debate_id: str) -> dict:
    from soxl_alert.agents.adjudicate import adjudicate as run
    from soxl_alert.features.dataset import build_dataset

    d = Debate(root, debate_id)
    sl = json.loads((d.dir / "shortlist.json").read_text(encoding="utf-8"))
    p3 = json.loads((root / "reports" / "phase3_baselines.json").read_text(encoding="utf-8"))
    out = run(build_dataset(cfg, root), cfg["baselines"], p3["results"], sl["candidates"])
    (d.dir / "adjudication.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    return out
