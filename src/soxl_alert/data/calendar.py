"""NYSE trading calendar derived from the exchange's holiday rules.

No third-party calendar package is used: the rules are short, and deriving them keeps the
project dependency-free and testable. Unscheduled closures cannot be derived, so they are
listed explicitly in ``UNSCHEDULED_CLOSURES``.

Rules (NYSE, current since 2022 for Juneteenth):
- New Year's Day, Martin Luther King Jr. Day (3rd Mon Jan, since 1998), Washington's Birthday
  (3rd Mon Feb), Good Friday, Memorial Day (last Mon May), Juneteenth (Jun 19, since 2022),
  Independence Day (Jul 4), Labor Day (1st Mon Sep), Thanksgiving (4th Thu Nov), Christmas.
- A holiday on Saturday is observed on Friday, on Sunday on Monday -- except New Year's Day on a
  Saturday, which is not observed (that Friday belongs to the previous year and the market
  trades it).
Half days (early closes) are sessions and are not modelled here.
"""

from __future__ import annotations

import datetime as dt
from functools import cache

import pandas as pd

# Market-wide closures that no rule produces.
UNSCHEDULED_CLOSURES: dict[dt.date, str] = {
    dt.date(2001, 9, 11): "September 11 attacks",
    dt.date(2001, 9, 12): "September 11 attacks",
    dt.date(2001, 9, 13): "September 11 attacks",
    dt.date(2001, 9, 14): "September 11 attacks",
    dt.date(2004, 6, 11): "National day of mourning, President Reagan",
    dt.date(2007, 1, 2): "National day of mourning, President Ford",
    dt.date(2012, 10, 29): "Hurricane Sandy",
    dt.date(2012, 10, 30): "Hurricane Sandy",
    dt.date(2018, 12, 5): "National day of mourning, President G. H. W. Bush",
    dt.date(2025, 1, 9): "National day of mourning, President Carter",
}


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    first = dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + dt.timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> dt.date:
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def _easter(year: int) -> dt.date:
    """Gregorian Easter Sunday (anonymous Gregorian / Meeus-Jones-Butcher algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day = divmod(h + ell - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def _observed(day: dt.date) -> dt.date:
    if day.weekday() == 5:
        return day - dt.timedelta(days=1)
    if day.weekday() == 6:
        return day + dt.timedelta(days=1)
    return day


@cache
def holidays(year: int) -> dict[dt.date, str]:
    """Scheduled full-day NYSE holidays observed in ``year``."""
    out: dict[dt.date, str] = {}
    new_year = dt.date(year, 1, 1)
    if new_year.weekday() != 5:  # Saturday New Year is not observed
        out[_observed(new_year)] = "New Year's Day"
    if year >= 1998:
        out[_nth_weekday(year, 1, 0, 3)] = "Martin Luther King Jr. Day"
    out[_nth_weekday(year, 2, 0, 3)] = "Washington's Birthday"
    out[_easter(year) - dt.timedelta(days=2)] = "Good Friday"
    out[_last_weekday(year, 5, 0)] = "Memorial Day"
    if year >= 2022:
        out[_observed(dt.date(year, 6, 19))] = "Juneteenth"
    out[_observed(dt.date(year, 7, 4))] = "Independence Day"
    out[_nth_weekday(year, 9, 0, 1)] = "Labor Day"
    out[_nth_weekday(year, 11, 3, 4)] = "Thanksgiving Day"
    out[_observed(dt.date(year, 12, 25))] = "Christmas Day"
    return out


def closure_reason(day: dt.date) -> str | None:
    """Why the NYSE is closed on ``day``, or None if it is a session."""
    if day.weekday() >= 5:
        return "weekend"
    if day in UNSCHEDULED_CLOSURES:
        return UNSCHEDULED_CLOSURES[day]
    return holidays(day.year).get(day)


def is_session(day: dt.date) -> bool:
    return closure_reason(day) is None


def sessions(start: dt.date, end: dt.date) -> pd.DatetimeIndex:
    """All NYSE sessions in [start, end], inclusive."""
    days = pd.date_range(start, end, freq="D")
    keep = [d for d in days if is_session(d.date())]
    return pd.DatetimeIndex(keep, name="date")


def last_session_on_or_before(day: dt.date) -> dt.date:
    while not is_session(day):
        day -= dt.timedelta(days=1)
    return day
