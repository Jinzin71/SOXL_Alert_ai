import json
import re

import pytest
from conftest import ROOT

from soxl_alert.agents.debate import MAX_SHORTLIST, Debate
from soxl_alert.agents.roles import ROLE_IDS, ROLES
from soxl_alert.agents.schema import validate_critique, validate_proposal

FEATS = {"rsi", "rv_20", "vix", "dist_e_upper"}
BRIEF = "## Feature list\n\n" + "\n".join(f"- `{f}` - g - d" for f in sorted(FEATS)) + "\n"


def proposal(pid, role, **over):
    p = {
        "id": pid,
        "role": role,
        "hypothesis": "h",
        "target": {"scenario": "barrier_vol", "horizon": 3, "direction": "down"},
        "features": ["rsi", "rv_20"],
        "model_family": "lightgbm",
        "parameters": {"num_leaves": 7},
        "expected_mechanism": "m",
        "failure_modes": ["f"],
        "validation_plan": "v",
        "acceptance_criterion": {
            "metric": "pr_auc",
            "baseline": "best_phase3",
            "min_delta": 0.01,
            "require_ci_above_zero": True,
            "max_ece": None,
            "min_years_better": 6,
        },
        "evidence": ["e"],
    }
    p.update(over)
    return p


def test_valid_proposal_and_each_kind_of_error():
    assert validate_proposal(proposal("quant-1", "quant"), FEATS) == []
    bad = proposal(
        "quant-1", "quant", features=["nope"], model_family="svm", parameters={"num_leaves": 1000}
    )
    errs = " ".join(validate_proposal(bad, FEATS))
    assert "unknown features" in errs and "model_family" in errs
    p = proposal("q-1", "quant", parameters={"num_leaves": 1000})
    assert any("outside" in e for e in validate_proposal(p, FEATS))
    p = proposal("q-1", "quant")
    p["acceptance_criterion"]["baseline"] = "oos"
    assert any("baseline" in e for e in validate_proposal(p, FEATS))
    del p["hypothesis"]
    assert validate_proposal(p, FEATS) == ["missing field 'hypothesis'"]


def test_critique_validation():
    ok = {
        "proposal_id": "quant-1",
        "issues": [{"category": "leakage", "severity": "blocking", "detail": "x"}],
    }
    assert validate_critique(ok, {"quant-1"}) == []
    assert validate_critique({**ok, "proposal_id": "zz"}, {"quant-1"})


def reply(obj):
    return "some reasoning\n```json\n" + json.dumps(obj, ensure_ascii=False) + "\n```\n"


@pytest.fixture
def debate(tmp_path):
    return Debate.create(tmp_path, BRIEF, {"mechanism": "test"}, "D-test")


def run_rounds(d, withdraw=()):
    for role in ROLES:
        d.prompt(1, role)
        props = [
            proposal(f"{role.id}-1", role.id),
            proposal(
                f"{role.id}-2",
                role.id,
                features=["vix"],
                model_family="logreg",
                parameters={"C": 0.1},
            ),
        ]
        assert d.record(1, role.id, reply({"role": role.id, "proposals": props}), {}) == []
    for role in ROLES:
        text = d.prompt(2, role)
        assert f'"{role.id}-1"' not in text  # own proposals are not critiqued by their author
        crit = [
            {
                "proposal_id": f"{o}-{n}",
                "issues": [
                    {
                        "category": "overfit",
                        "severity": "minor",
                        "detail": "d",
                        "requested_change": "c",
                    }
                ],
            }
            for o in ROLE_IDS
            if o != role.id
            for n in (1, 2)
        ]
        assert d.record(2, role.id, reply({"role": role.id, "critiques": crit}), {}) == []
    for role in ROLES:
        d.prompt(3, role)
        own = d.load(1, role.id)["proposals"]
        revs = [
            {
                "proposal_id": p["id"],
                "status": "withdrawn" if p["id"] in withdraw else "revised",
                "responses": [],
                "proposal": p,
            }
            for p in own
        ]
        assert d.record(3, role.id, reply({"role": role.id, "revisions": revs}), {}) == []


def test_round1_prompts_are_independent(debate):
    texts = {r.id: debate.prompt(1, r) for r in ROLES}
    for text in texts.values():
        assert "BRIEFING" in text and "PROPOSALS:" not in text
    assert len({t.split("BRIEFING", 1)[1] for t in texts.values()}) == len(ROLES)  # role-specific
    briefings = {t.split("BRIEFING", 1)[1].split("ROUND 1")[0] for t in texts.values()}
    assert len(briefings) == 1  # identical shared evidence


def test_full_flow_records_and_shortlists(debate):
    run_rounds(debate, withdraw={"critic-2"})
    m = debate.manifest()
    assert len(m["calls"]) == 12 and all(c["parsed"] for c in m["calls"])
    assert all(len(c["prompt_sha256"]) == 64 for c in m["calls"])
    sl = debate.shortlist()
    ids = [p["id"] for p in sl["candidates"]]
    reasons = {r["id"]: r["reason"] for r in sl["rejected"]}
    assert "critic-2" in reasons and "withdrawn" in reasons["critic-2"]
    # every role's "-1" proposal has the same spec: only the first survives as a candidate
    assert ids.count("technical-1") == 1 and "quant-1" not in ids
    assert "duplicate" in reasons["quant-1"]
    assert len(ids) <= MAX_SHORTLIST
    assert (debate.dir / "raw" / "round3_critic.txt").exists()


def test_invalid_reply_is_recorded_with_errors(debate):
    debate.prompt(1, ROLES[0])
    errs = debate.record(1, "technical", "I think RSI works.", {})
    assert errs and "unparseable" in errs[0]
    assert debate.manifest()["calls"][0]["parsed"] is False


def test_briefing_contains_no_oos_period_dates():
    p3 = ROOT / "reports" / "phase3_baselines.json"
    if not p3.exists():
        pytest.skip("phase 3 report not generated")
    from soxl_alert.agents.briefing import build_briefing
    from soxl_alert.features.build import FeatureSpec

    text = build_briefing(ROOT, [FeatureSpec("rsi", "rsi", "d", "f", "u", ("soxl",), 1)])
    dates = re.findall(r"20(2[4-9])-\d\d-\d\d", text)
    assert dates == ["24"]  # only the sealed OOS start itself is mentioned
    assert "2024-01-02 is sealed" in text


def test_holm_adjustment_matches_hand_computation():
    from soxl_alert.reports.phase4_report import holm

    # sorted p: 0.01, 0.02, 0.04 -> 3*0.01, max(0.03, 2*0.02), max(0.04, 1*0.04)
    assert holm([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])
    assert holm([0.6, 0.9]) == pytest.approx([1.0, 1.0])


def test_access_audit_flags_reads_outside_own_prompt(tmp_path):
    from soxl_alert.agents.access_audit import audit

    d = tmp_path / "D"
    (d / "prompts").mkdir(parents=True)
    own = d / "prompts" / "round1_critic.md"
    own.write_text("p", encoding="utf-8")
    calls = [
        {"round": 1, "role": "critic", "agent_id": "a1"},
        {"round": 1, "role": "quant", "agent_id": "a2"},
    ]
    (d / "manifest.json").write_text(json.dumps({"debate_id": "D", "calls": calls}))
    tr = tmp_path / "tr"
    tr.mkdir()

    def line(name, inp):
        return json.dumps(
            {"message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}
        )

    (tr / "agent-a1.jsonl").write_text(
        line("Read", {"file_path": str(own)}) + "\n" + line("SubagentHandback", {}) + "\n"
    )
    (tr / "agent-a2.jsonl").write_text(
        line("Read", {"file_path": str(d / "prompts" / "round1_quant.md")})
        + "\n"
        + line("Read", {"file_path": "/data/raw/oos.csv"})
        + "\n"
        + line("Bash", {"command": "ls"})
        + "\n"
    )
    doc = audit(d, tr)
    by_role = {r["role"]: r for r in doc["agents"]}
    assert by_role["critic"]["outside_own_prompt"] == []
    assert [c["tool"] for c in by_role["quant"]["outside_own_prompt"]] == ["Read", "Bash"]
    assert doc["n_calls_outside_own_prompt"] == 2
