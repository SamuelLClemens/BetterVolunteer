"""GM1 rhythm: "N months in a row" with one pause month a year; the month in progress is never a miss, and nothing weekly or daily can break it."""

from datetime import date

from apps.quests.days import Day
from apps.quests.rhythm import build


def months(*pairs):
    """One verified day in each (year, month)."""
    return tuple(Day(date(year, month, 15), 60, 60) for year, month in pairs)


def test_no_days_no_rhythm():
    found = build((), date(2026, 5, 10))
    assert (found.months, found.this_month, found.pause_free) == (0, False, True)


def test_months_in_a_row_with_this_month_covered():
    found = build(months((2026, 3), (2026, 4), (2026, 5)), date(2026, 5, 10))
    assert (found.months, found.this_month, found.pauses) == (3, True, ())


def test_the_month_in_progress_is_never_a_miss():
    found = build(months((2026, 3), (2026, 4)), date(2026, 5, 1))
    assert (found.months, found.this_month) == (2, False)


def test_one_pause_month_keeps_the_chain():
    found = build(months((2026, 1), (2026, 3), (2026, 4)), date(2026, 4, 20))
    assert (found.months, found.pauses, found.pause_free) == (3, ((2026, 2),), False)


def test_a_second_missed_month_in_a_year_ends_the_chain():
    found = build(months((2026, 1), (2026, 4)), date(2026, 4, 20))
    assert found.months == 1  # March is the pause, February is the second miss: January is out


def test_a_pause_is_one_a_calendar_year():
    found = build(months((2025, 9), (2025, 11), (2026, 1), (2026, 3)), date(2026, 3, 5))
    assert found.months == 3  # February and December are pauses; October is a second miss in 2025
    assert found.pauses == ((2025, 12), (2026, 2))


def test_a_chain_that_crosses_the_new_year_can_pause_in_each_year():
    found = build(months((2025, 10), (2025, 12), (2026, 2), (2026, 3)), date(2026, 3, 5))
    assert found.months == 4 and found.pauses == ((2025, 11), (2026, 1))
    assert found.pause_free is False


def test_a_long_quiet_spell_resets_the_rhythm_to_zero():
    found = build(months((2025, 1), (2025, 2)), date(2026, 6, 5))
    assert (found.months, found.pauses, found.pause_free) == (0, (), True)


def test_one_day_in_a_month_is_enough_and_which_day_does_not_matter():
    first = (Day(date(2026, 5, 1), 15, 15),)
    last = (Day(date(2026, 5, 31), 600, 600),)
    assert build(first, date(2026, 5, 31)).months == build(last, date(2026, 5, 31)).months == 1


def test_a_pause_still_free_this_year_is_reported():
    found = build(months((2026, 2), (2026, 3)), date(2026, 3, 10))
    assert found.pause_free is True
