"""Tripwire: the final OOS boundary may only change with the user's explicit approval.

Changing it requires editing this test too, together with the report CLAUDE.md asks for
(dates, share of data, sessions, event counts, lost development rows) and the approval date.
"""

import datetime as dt

from soxl_alert.config import load_config
from soxl_alert.research.periods import ResearchPeriods

APPROVED_OOS_START = dt.date(2024, 1, 2)  # confirmed by the user on 2026-11-04
APPROVED_EMBARGO = 5


def test_final_oos_boundary_is_the_approved_one():
    p = ResearchPeriods.from_config(load_config())
    assert p.final_oos_start == APPROVED_OOS_START
    assert p.embargo_sessions == APPROVED_EMBARGO


def test_final_oos_evaluated_exactly_once():
    """The one registered final OOS evaluation ran on 2026-11-05 (REG-4bb43ef43d6d4636). The flag
    stays true for good; the lock and the result are committed and must not be removed."""
    import json

    from conftest import ROOT

    assert load_config()["research"]["oos_evaluated"] is True
    oos = ROOT / "experiments" / "oos"
    lock = json.loads((oos / "LOCK").read_text())
    result = json.loads((oos / "result.json").read_text())
    assert lock["registration_id"] == result["registration_id"] == "REG-4bb43ef43d6d4636"
    assert result["operational_approval"] == "NOT_GRANTED"
