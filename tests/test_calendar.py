import datetime as dt

import pytest

from soxl_alert.data import calendar


@pytest.mark.parametrize(
    "year,count",
    # Published NYSE session counts (2012 and 2025 include the unscheduled closures).
    [(2012, 250), (2019, 252), (2021, 252), (2022, 251), (2023, 250), (2024, 252), (2025, 250)],
)
def test_sessions_per_year(year, count):
    assert len(calendar.sessions(dt.date(year, 1, 1), dt.date(year, 12, 31))) == count


@pytest.mark.parametrize(
    "day,reason",
    [
        (dt.date(2024, 3, 29), "Good Friday"),
        (dt.date(2022, 6, 20), "Juneteenth"),  # Sunday the 19th, observed Monday
        (dt.date(2021, 12, 24), "Christmas Day"),  # Saturday the 25th, observed Friday
        (dt.date(2012, 10, 29), "Hurricane Sandy"),
        (dt.date(2025, 1, 9), "National day of mourning, President Carter"),
        (dt.date(2026, 11, 26), "Thanksgiving Day"),
    ],
)
def test_known_closures(day, reason):
    assert calendar.closure_reason(day) == reason


def test_saturday_new_year_is_not_observed():
    # 2022-01-01 was a Saturday: the NYSE traded Friday 2021-12-31.
    assert calendar.is_session(dt.date(2021, 12, 31))


def test_juneteenth_not_before_2022():
    assert calendar.is_session(dt.date(2021, 6, 18))


def test_last_session_on_or_before():
    assert calendar.last_session_on_or_before(dt.date(2026, 11, 1)) == dt.date(2026, 10, 30)
