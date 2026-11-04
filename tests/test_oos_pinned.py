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


def test_final_oos_not_yet_evaluated():
    """The final OOS evaluation has not been run (user decision 2026-11-04). Flipping this flag
    is allowed only after the approved one-time evaluation is recorded."""
    assert load_config()["research"]["oos_evaluated"] is False
