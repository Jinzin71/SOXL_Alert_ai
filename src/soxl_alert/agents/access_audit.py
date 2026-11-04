"""What each Phase 4 sub-agent actually did, read from the session's own transcripts.

A sub-agent's instruction "read only your prompt file" is not enforced by its tool permissions
(``general-purpose`` sub-agents may use every tool). This module separates the two facts: it lists
every tool call each recorded sub-agent made, from the transcript the Claude Code session keeps
for it (``<transcripts>/agent-<id>.jsonl``, outside the repository), and flags any call that is
not a Read of that agent's own prompt file. The transcripts are not committed (they carry session
context); their SHA-256 is recorded so the audit can be checked against them.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ALLOWED_FINAL_TOOLS = {"SubagentHandback"}


def tool_calls(transcript: Path) -> list[dict]:
    calls = []
    for line in transcript.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg = event.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                inp = block.get("input") or {}
                calls.append(
                    {
                        "tool": block.get("name"),
                        "path": inp.get("file_path"),
                        "offset": inp.get("offset"),
                        "limit": inp.get("limit"),
                        "other_input_keys": sorted(
                            k for k in inp if k not in ("file_path", "offset", "limit")
                        ),
                    }
                )
    return calls


def audit(debate_dir: Path, transcripts: Path) -> dict:
    manifest = json.loads((debate_dir / "manifest.json").read_text(encoding="utf-8"))
    rows, n_violations = [], 0
    for call in manifest["calls"]:
        agent_id = call.get("agent_id")
        if not agent_id:
            continue
        prompt = (debate_dir / "prompts" / f"round{call['round']}_{call['role']}.md").resolve()
        path = transcripts / f"agent-{agent_id}.jsonl"
        if not path.exists():
            rows.append(
                {
                    "round": call["round"],
                    "role": call["role"],
                    "agent_id": agent_id,
                    "transcript": "missing",
                }
            )
            n_violations += 1
            continue
        calls = tool_calls(path)
        bad = [
            c
            for c in calls
            if c["tool"] not in ALLOWED_FINAL_TOOLS
            and not (c["tool"] == "Read" and c["path"] and Path(c["path"]).resolve() == prompt)
        ]
        n_violations += len(bad)
        rows.append(
            {
                "round": call["round"],
                "role": call["role"],
                "agent_id": agent_id,
                "transcript_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "tool_calls": [
                    {
                        **c,
                        "path": str(Path(c["path"]).resolve().relative_to(debate_dir.resolve()))
                        if c["path"]
                        and Path(c["path"]).resolve().is_relative_to(debate_dir.resolve())
                        else c["path"],
                    }
                    for c in calls
                ],
                "outside_own_prompt": bad,
            }
        )
    return {
        "debate_id": manifest["debate_id"],
        "tool_permission": "general-purpose sub-agents: all tools available; the file restriction "
        "was a prompt instruction, not a permission",
        "access_record": "tool calls extracted from the session's sub-agent transcripts "
        "(not committed; SHA-256 per transcript below)",
        "agents": rows,
        "n_calls_outside_own_prompt": n_violations,
    }


def write(debate_dir: Path, transcripts: Path) -> Path:
    out = debate_dir / "access_audit.json"
    out.write_text(
        json.dumps(audit(debate_dir, transcripts), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out
