"""Phase 4 report: the debate record and the Python adjudication."""

from __future__ import annotations

import json
from pathlib import Path


def holm(pvalues: list[float]) -> list[float]:
    """Holm step-down adjusted p-values, in the input order (information only)."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    out = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        out[i] = running
    return out


def to_markdown(debate_dir: Path) -> str:
    m = json.loads((debate_dir / "manifest.json").read_text(encoding="utf-8"))
    sl = json.loads((debate_dir / "shortlist.json").read_text(encoding="utf-8"))
    adj = json.loads((debate_dir / "adjudication.json").read_text(encoding="utf-8"))
    o = [
        "# Phase 4 report: multi-agent research and Python adjudication",
        "",
        f"Debate `{m['debate_id']}` (prompt version {m['prompt_version']}, briefing sha256 "
        f"`{m['briefing_sha256'][:16]}…`). Generated from `experiments/agent_debate/"
        f"{m['debate_id']}/`; do not edit by hand.",
        "",
        "## Execution",
        "",
        *[f"- **{k}**: {v}" for k, v in m["execution"].items()],
        f"- **budget**: {json.dumps(m['budget'])}",
        "",
        "| round | role | parsed | validation errors | model | started | finished | usage |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for c in m["calls"]:
        o.append(
            f"| {c['round']} | {c['role']} | {c['parsed']} | {len(c['validation_errors'])} | "
            f"{c.get('model', '')} | {c.get('started', '')} | {c.get('finished', '')} | "
            f"{json.dumps(c.get('usage', ''))} |"
        )
    o += ["", "## Proposals by round", ""]
    for role in ("technical", "quant", "regime", "critic"):
        r1 = json.loads((debate_dir / "round1" / f"{role}.json").read_text(encoding="utf-8"))
        r3 = json.loads((debate_dir / "round3" / f"{role}.json").read_text(encoding="utf-8"))
        status = {rv["proposal_id"]: rv["status"] for rv in r3["revisions"]}
        for p in r1["proposals"]:
            t = p["target"]
            o.append(
                f"- `{p['id']}` ({status.get(p['id'], '?')}): {t['scenario']} h{t['horizon']} "
                f"{t['direction']}, {p['model_family']} - {p['hypothesis']}"
            )
    crit = {}
    for role in ("technical", "quant", "regime", "critic"):
        r2 = json.loads((debate_dir / "round2" / f"{role}.json").read_text(encoding="utf-8"))
        for c in r2["critiques"]:
            for i in c["issues"]:
                crit[i["severity"]] = crit.get(i["severity"], 0) + 1
    o += ["", f"Round-2 critique issues by severity: `{json.dumps(crit)}`", ""]
    o += ["## Shortlist (deterministic rule)", "", f"Rule: {sl['rule']}", ""]
    o += [f"- rejected `{r['id']}`: {r['reason']}" for r in sl["rejected"]]
    o += [
        "",
        "## Adjudication (development walk-forward 2014-2023, same protocol as Phase 3)",
        "",
        adj["multiple_testing_note"],
        "",
        "| candidate | target | family | features | baseline | baseline PR | candidate PR | Δ | "
        "Δ 90% CI | years better | ECE | checks | PASS |",
        "|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---|---|",
    ]
    results = adj["results"]
    for r in results:
        checks = ", ".join(
            f"{k}={'ok' if v else 'fail'}" for k, v in r["checks"].items() if v is not None
        )
        o.append(
            f"| `{r['id']}` | {r['target']} | {r['model_family']} | {r['n_features']} | "
            f"{r['baseline']} | {r['baseline_pr_auc']:.3f} | {r['candidate']['pr_auc']:.3f} | "
            f"{r['delta']:+.3f} | {r['delta_ci90'][0]:+.3f} .. {r['delta_ci90'][1]:+.3f} | "
            f"{r['years_better']}/10 | {r['candidate']['ece']:.3f} | {checks} | "
            f"{'**yes**' if r['passed'] else 'no'} |"
        )
    o += [
        "",
        f"**{adj['n_passed']} of {adj['n_candidates']} candidates passed their own criterion.**",
        "",
        "## Context (information only; does not change PASS)",
        "",
        "Each candidate chose its own baseline. The table below also compares it with the best "
        "Phase 3 model for its target, and adjusts the bootstrap probability that it is no "
        "better than its own baseline (P(Δ≤0)) for the number of candidates tried (Holm). "
        "P(Δ≤0) comes from 500 block-bootstrap replicates, so 0.000 means below 1/500.",
        "",
        "| candidate | best Phase 3 | best Phase 3 PR | candidate PR | Δ vs best Phase 3 | "
        "P(Δ≤0) | Holm-adjusted |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    adjusted = holm([r["p_delta_le_0"] for r in results])
    for r, h in zip(results, adjusted, strict=True):
        best_pr = r.get("best_phase3_pr_auc")
        vs_best = "n/a" if best_pr is None else f"{r['candidate']['pr_auc'] - best_pr:+.3f}"
        best_txt = "n/a" if best_pr is None else f"{best_pr:.3f}"
        o.append(
            f"| `{r['id']}` | {r['best_phase3']} | {best_txt} | {r['candidate']['pr_auc']:.3f} | "
            f"{vs_best} | {r['p_delta_le_0']:.3f} | {h:.3f} |"
        )
    o.append("")
    return "\n".join(o)


def write(debate_dir: Path, reports_dir: Path) -> Path:
    path = reports_dir / "phase4_report.md"
    path.write_text(to_markdown(debate_dir) + "\n", encoding="utf-8")
    return path
