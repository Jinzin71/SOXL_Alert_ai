"""Approval C (user decision 2026-11-06): evaluation starts after the registration commit.

d = the America/New_York calendar date of the commit that registers the final preregistration.
The embargo is the first ``embargo_sessions`` NYSE sessions strictly after d; the first evaluation
row is the next session. Every row from the new-data start (2026-11-04) to the last embargo
session is neither a development row nor an evaluation row (its label is never computed).
"""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from soxl_alert.data import calendar as cal

NEW_YORK = ZoneInfo("America/New_York")


def evaluation_window(
    commit_time: dt.datetime, embargo_sessions: int, new_data_first_bar: dt.date
) -> dict:
    if commit_time.tzinfo is None:
        raise ValueError("commit time must be timezone-aware")
    d = commit_time.astimezone(NEW_YORK).date()
    after = cal.sessions(d + dt.timedelta(days=1), d + dt.timedelta(days=60))
    embargo = [x.date() for x in after[:embargo_sessions]]
    first = after[embargo_sessions].date()
    return {
        "registration_date_et": d.isoformat(),
        "embargo_sessions": [x.isoformat() for x in embargo],
        "first_evaluation_row": first.isoformat(),
        "unused_rows_from": new_data_first_bar.isoformat(),
        "unused_rows_to": (embargo[-1] if embargo else d).isoformat(),
    }
