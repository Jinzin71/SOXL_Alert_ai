"""Research roles for the multi-agent protocol (plan section 5).

Agents generate and criticise hypotheses; they never decide. Only the Python adjudication
(``agents/adjudicate.py``) can qualify a candidate, against a machine-checkable acceptance
criterion, on the development period only.
"""

from __future__ import annotations

from dataclasses import dataclass

PROMPT_VERSION = "p4-v1"


@dataclass(frozen=True)
class Role:
    id: str
    title: str
    mandate: str


ROLES = (
    Role(
        "technical",
        "Agent 1 - Technical Analyst",
        "Propose hypotheses from RSI, Signal, Stochastic %K/%D, the E-band envelope, MA5/MA20, "
        "price and volume sequence patterns (chart-reading ideas expressed with existing features).",
    ),
    Role(
        "quant",
        "Agent 2 - Quant Researcher",
        "Propose statistical/ML candidates: model family, feature subsets, regularisation and "
        "fixed parameters; argue from the Phase 3 baseline evidence, robustness and importances.",
    ),
    Role(
        "regime",
        "Agent 3 - Regime Analyst",
        "Study trend/range and high/low-volatility regimes: which targets are predictable in which "
        "regime, regime-conditional models or features, and regime-specific failure.",
    ),
    Role(
        "critic",
        "Agent 4 - Independent Critic",
        "Audit for leakage, overfitting, label flaws, small samples, late signals, calibration, "
        "selection bias and reproducibility. Propose control/falsification experiments that would "
        "show a claimed edge is spurious.",
    ),
)
ROLE_IDS = tuple(r.id for r in ROLES)
