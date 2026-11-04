"""Multi-agent debate bookkeeping: briefing, prompts, verbatim records, shortlist.

Execution model (documented in docs/phase4_agents.md): the agents are Claude Code sub-agents
launched by the orchestrating session with its Agent tool. No Claude API is called from this code
and no API key is used. This module only prepares prompts and records what came back, so that every
round is reproducible from files: prompt text (and its sha256), verbatim reply, parsed JSON,
validation errors, timing and reported usage.

Rounds (plan section 5):
1. independent proposals -- every role gets the same briefing and nothing from other roles;
2. critique -- every role reviews the other roles' round-1 proposals;
3. rebuttal and revision -- every role answers the critiques of its own proposals;
4. shortlist -- deterministic code, not opinion (``shortlist``);
5. adjudication -- Python experiments on the development period (``agents/adjudicate.py``).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path

from soxl_alert.agents.roles import PROMPT_VERSION, ROLES, Role
from soxl_alert.agents.schema import (
    BASELINES,
    CRITIQUE_CATEGORIES,
    HORIZONS,
    MODEL_FAMILIES,
    PARAM_BOUNDS,
    SCENARIOS,
    SEVERITIES,
    validate_critique,
    validate_proposal,
)

DEBATE_ROOT = Path("experiments") / "agent_debate"
MAX_PROPOSALS_PER_ROLE = 3
MAX_SHORTLIST_PER_ROLE = 2
MAX_SHORTLIST = 8

RULES = f"""\
Hard rules (violating any of them makes the output invalid):
- You only propose and criticise. You do not run code, read files, browse, or compute results;
  do not use any tools. Python experiments on the development period decide later.
- Use only the information in this briefing. The final out-of-sample period (from 2024-01-02) is
  sealed: do not ask for it, guess it or reason about events in it.
- Features must be names from the feature list in the briefing, or the string "all".
- target = {{"scenario": one of {list(SCENARIOS)}, "horizon": one of {list(HORIZONS)},
  "direction": "up" | "down"}}.
- model_family is one of {list(MODEL_FAMILIES)}; parameters only from these bounded ranges:
  {json.dumps(PARAM_BOUNDS)}. Unspecified parameters keep the Phase 3 defaults.
- acceptance_criterion = {{"metric": "pr_auc", "baseline": one of {list(BASELINES)},
  "min_delta": number, "require_ci_above_zero": true|false, "max_ece": number|null,
  "min_years_better": integer 0..10|null}}. It must be decidable by Python on the pooled
  2014-2023 walk-forward test rows (10 test years). "best_phase3" = the best non-naive Phase 3 model
  on that target.
- Reply with ONE JSON object in a ```json fenced block, nothing after it. Write the text fields in
  Korean (the user reads Korean); keep keys, feature names and enum values in English.
"""

PROPOSAL_TEMPLATE = """\
{"id": "<role>-<n>", "role": "<role>", "hypothesis": "...",
 "target": {"scenario": "...", "horizon": 3, "direction": "up"},
 "features": ["..."] or "all", "model_family": "...", "parameters": {},
 "expected_mechanism": "...", "failure_modes": ["..."], "validation_plan": "...",
 "acceptance_criterion": {"metric": "pr_auc", "baseline": "best_phase3", "min_delta": 0.01,
   "require_ci_above_zero": true, "max_ece": null, "min_years_better": 6},
 "evidence": ["which briefing numbers support it"]}"""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Debate:
    def __init__(self, root: Path, debate_id: str):
        self.root = Path(root)
        self.id = debate_id
        self.dir = self.root / DEBATE_ROOT / debate_id

    # ---------------------------------------------------------------- setup
    @classmethod
    def create(cls, root: Path, briefing: str, execution: dict, debate_id: str | None = None):
        now = dt.datetime.now(dt.UTC)
        debate_id = debate_id or f"D4-{now:%Y%m%dT%H%M%SZ}"
        d = cls(root, debate_id)
        if d.dir.exists():
            raise FileExistsError(d.dir)
        d.dir.mkdir(parents=True)
        (d.dir / "briefing.md").write_text(briefing, encoding="utf-8")
        d._write_manifest(
            {
                "debate_id": debate_id,
                "created_utc": now.isoformat(timespec="seconds"),
                "prompt_version": PROMPT_VERSION,
                "briefing_sha256": sha256_text(briefing),
                "execution": execution,
                "budget": {
                    "roles": len(ROLES),
                    "rounds_with_agents": 3,
                    "max_agent_calls": 3 * len(ROLES),
                    "max_proposals_per_role": MAX_PROPOSALS_PER_ROLE,
                    "max_shortlist": MAX_SHORTLIST,
                },
                "calls": [],
            }
        )
        return d

    def manifest(self) -> dict:
        return json.loads((self.dir / "manifest.json").read_text(encoding="utf-8"))

    def _write_manifest(self, m: dict) -> None:
        (self.dir / "manifest.json").write_text(
            json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    def briefing(self) -> str:
        return (self.dir / "briefing.md").read_text(encoding="utf-8")

    def feature_names(self) -> set[str]:
        m = re.findall(r"^- `([a-z0-9_]+)`", self.briefing(), flags=re.M)
        return set(m)

    # -------------------------------------------------------------- prompts
    def prompt(self, round_no: int, role: Role) -> str:
        head = (
            f"You are {role.title} in a bounded research debate about SOXL surge/crash early "
            f"warnings (prompt version {PROMPT_VERSION}, round {round_no}).\nYour mandate: "
            f"{role.mandate}\n\n{RULES}\n"
        )
        brief = "BRIEFING (development-period evidence only)\n\n" + self.briefing()
        if round_no == 1:
            task = (
                f"ROUND 1 - independent proposals. You have not seen any other agent's work. "
                f"Propose 1 to {MAX_PROPOSALS_PER_ROLE} candidates within your mandate. Each "
                f"must be a falsifiable, testable claim with a machine-checkable acceptance "
                f"criterion; prefer candidates that could beat the strong rule_vol / best_phase3 "
                f"baselines, and say honestly when an idea is likely to fail.\n\nReply:\n"
                f'```json\n{{"role": "{role.id}", "proposals": [{PROPOSAL_TEMPLATE}]}}\n```'
            )
        elif round_no == 2:
            others = [self.load(1, r.id) for r in ROLES if r.id != role.id]
            props = [p for o in others for p in o["proposals"]]
            task = (
                "ROUND 2 - critique. Review EVERY proposal below from the other roles. For each, "
                f"list concrete issues (category one of {list(CRITIQUE_CATEGORIES)}, severity one "
                f"of {list(SEVERITIES)}) and the change that would fix it. 'blocking' = the test "
                "would be invalid or meaningless as specified.\n\nPROPOSALS:\n```json\n"
                + json.dumps(props, ensure_ascii=False, indent=1)
                + '\n```\n\nReply:\n```json\n{"role": "'
                + role.id
                + '", "critiques": [{"proposal_id": "...", "issues": [{"category": "...", '
                '"severity": "...", "detail": "...", "requested_change": "..."}]}]}\n```'
            )
        elif round_no == 3:
            own = self.load(1, role.id)["proposals"]
            critiques = []
            for r in ROLES:
                if r.id == role.id:
                    continue
                for c in self.load(2, r.id)["critiques"]:
                    if c["proposal_id"] in {p["id"] for p in own}:
                        critiques.append({"from": r.id, **c})
            task = (
                "ROUND 3 - rebuttal and revision. Below are your round-1 proposals and every "
                "critique of them. For each proposal choose status 'revised', 'unchanged' or "
                "'withdrawn'; answer each critique (accept and change, or rebut with reasons), and "
                "give the final proposal (same id, same schema). Withdraw what cannot be fixed.\n\n"
                "YOUR PROPOSALS:\n```json\n"
                + json.dumps(own, ensure_ascii=False, indent=1)
                + "\n```\nCRITIQUES:\n```json\n"
                + json.dumps(critiques, ensure_ascii=False, indent=1)
                + '\n```\n\nReply:\n```json\n{"role": "'
                + role.id
                + '", "revisions": [{"proposal_id": "...", "status": "revised", '
                '"responses": [{"from": "...", "issue": "...", "response": "..."}], '
                '"proposal": {...full proposal...}}]}\n```'
            )
        else:
            raise ValueError("agents take part in rounds 1-3 only")
        text = head + "\n" + brief + "\n\n" + task + "\n"
        path = self.dir / "prompts" / f"round{round_no}_{role.id}.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return text

    # ---------------------------------------------------------------- record
    @staticmethod
    def extract_json(raw: str) -> dict:
        blocks = re.findall(r"```json\s*(\{.*?\})\s*```", raw, flags=re.S)
        if blocks:
            return json.loads(blocks[-1])
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end < start:
            raise ValueError("no JSON object in reply")
        return json.loads(raw[start : end + 1])

    def record(self, round_no: int, role_id: str, raw: str, call: dict) -> list[str]:
        """Store the verbatim reply, parse and validate it; return validation errors."""
        rawp = self.dir / "raw" / f"round{round_no}_{role_id}.txt"
        rawp.parent.mkdir(exist_ok=True)
        rawp.write_text(raw, encoding="utf-8")
        errors: list[str] = []
        try:
            data = self.extract_json(raw)
        except (ValueError, json.JSONDecodeError) as exc:
            data, errors = None, [f"unparseable reply: {exc}"]
        if data is not None:
            errors = self._validate(round_no, role_id, data)
            out = self.dir / f"round{round_no}" / f"{role_id}.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        prompt = (self.dir / "prompts" / f"round{round_no}_{role_id}.md").read_text(
            encoding="utf-8"
        )
        m = self.manifest()
        m["calls"].append(
            {
                "round": round_no,
                "role": role_id,
                "prompt_sha256": sha256_text(prompt),
                "reply_sha256": sha256_text(raw),
                "raw_file": str(rawp.relative_to(self.dir)),
                "parsed": data is not None,
                "validation_errors": errors,
                **call,
            }
        )
        self._write_manifest(m)
        return errors

    def _validate(self, round_no: int, role_id: str, data: dict) -> list[str]:
        feats = self.feature_names()
        errs = []
        if data.get("role") != role_id:
            errs.append(f"role field is {data.get('role')!r}, expected {role_id!r}")
        if round_no == 1:
            props = data.get("proposals", [])
            if not 1 <= len(props) <= MAX_PROPOSALS_PER_ROLE:
                errs.append(f"expected 1..{MAX_PROPOSALS_PER_ROLE} proposals, got {len(props)}")
            for p in props:
                errs += [f"{p.get('id')}: {e}" for e in validate_proposal(p, feats)]
                if not str(p.get("id", "")).startswith(role_id + "-"):
                    errs.append(f"proposal id {p.get('id')} must start with '{role_id}-'")
        elif round_no == 2:
            ids = {
                p["id"] for r in ROLES if r.id != role_id for p in self.load(1, r.id)["proposals"]
            }
            seen = set()
            for c in data.get("critiques", []):
                errs += [f"{c.get('proposal_id')}: {e}" for e in validate_critique(c, ids)]
                seen.add(c.get("proposal_id"))
            if ids - seen:
                errs.append(f"no critique for {sorted(ids - seen)}")
        elif round_no == 3:
            own = {p["id"] for p in self.load(1, role_id)["proposals"]}
            for rv in data.get("revisions", []):
                if rv.get("proposal_id") not in own:
                    errs.append(f"revision for unknown proposal {rv.get('proposal_id')}")
                if rv.get("status") not in ("revised", "unchanged", "withdrawn"):
                    errs.append(f"{rv.get('proposal_id')}: bad status {rv.get('status')}")
                if rv.get("status") != "withdrawn":
                    errs += [
                        f"{rv.get('proposal_id')}: {e}"
                        for e in validate_proposal(rv.get("proposal", {}), feats)
                    ]
            missing = own - {rv.get("proposal_id") for rv in data.get("revisions", [])}
            if missing:
                errs.append(f"no revision for {sorted(missing)}")
        return errs

    def load(self, round_no: int, role_id: str) -> dict:
        return json.loads(
            (self.dir / f"round{round_no}" / f"{role_id}.json").read_text(encoding="utf-8")
        )

    # ------------------------------------------------------------- shortlist
    def shortlist(self) -> dict:
        """Deterministic: every valid, non-withdrawn round-3 proposal, at most
        ``MAX_SHORTLIST_PER_ROLE`` per role in the role's own order, duplicates (same target,
        features, family, parameters) removed, at most ``MAX_SHORTLIST`` in role order."""
        feats = self.feature_names()
        chosen, rejected, seen = [], [], set()
        for role in ROLES:
            kept = 0
            for rv in self.load(3, role.id)["revisions"]:
                p = rv.get("proposal", {})
                pid = rv.get("proposal_id")
                if rv.get("status") == "withdrawn":
                    rejected.append({"id": pid, "reason": "withdrawn by its author"})
                    continue
                errs = validate_proposal(p, feats)
                if errs:
                    rejected.append({"id": pid, "reason": "invalid: " + "; ".join(errs)})
                    continue
                key = json.dumps(
                    [p["target"], p["features"], p["model_family"], p["parameters"]], sort_keys=True
                )
                if key in seen:
                    rejected.append({"id": pid, "reason": "duplicate of an earlier candidate"})
                    continue
                if kept >= MAX_SHORTLIST_PER_ROLE or len(chosen) >= MAX_SHORTLIST:
                    rejected.append({"id": pid, "reason": "over the per-role or total budget"})
                    continue
                seen.add(key)
                kept += 1
                chosen.append(p)
        out = {"rule": self.shortlist.__doc__.strip(), "candidates": chosen, "rejected": rejected}
        (self.dir / "shortlist.json").write_text(
            json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return out
