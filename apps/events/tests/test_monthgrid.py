"""Month grid tests: week starts by language, February and leap years, month boundaries, the months the calendar opens, and each date cell."""

from datetime import date
from types import SimpleNamespace

import pytest
from django.utils import dates, translation

from apps.events import monthgrid

TODAY = date(2026, 10, 19)  # a Monday


def days_of(rows):
    return [cell.day for row in rows for cell in row]


@pytest.mark.parametrize("code", ["en", "he", "ar", "hi"])
def test_these_languages_start_the_week_on_sunday(code):
    assert monthgrid.first_weekday(code) == 6
    assert monthgrid.weeks((2026, 11), code)[0][0].weekday() == 6


@pytest.mark.parametrize("code", ["ru", "es", "fr", "pt-br", "de", "zh-hans"])
def test_these_languages_start_the_week_on_monday(code):
    assert monthgrid.first_weekday(code) == 0
    assert monthgrid.weeks((2026, 11), code)[0][0].weekday() == 0


def test_the_active_language_decides_when_none_is_given():
    with translation.override("he"):
        assert monthgrid.first_weekday() == 6
    with translation.override("de"):
        assert monthgrid.first_weekday() == 0


@pytest.mark.parametrize("month", [(2026, 11), (2026, 12), (2027, 2), (2028, 2), (2027, 5)])
@pytest.mark.parametrize("code", ["en", "de"])
def test_the_weeks_are_whole_and_cover_every_date_once(month, code):
    rows = monthgrid.weeks(month, code)
    shown = [day for row in rows for day in row]
    assert all(len(row) == 7 for row in rows)
    assert shown == sorted(set(shown))  # in order, no repeats
    assert (shown[-1] - shown[0]).days == len(shown) - 1  # no gaps
    inside = [day for day in shown if (day.year, day.month) == month]
    assert inside[0].day == 1 and inside[-1] == date(month[0], month[1], len(inside))
    assert rows[0][0] <= inside[0] <= rows[0][-1] and rows[-1][0] <= inside[-1] <= rows[-1][-1]


def test_february_has_28_days_in_a_common_year_and_29_in_a_leap_year():
    common = [d for row in monthgrid.weeks((2027, 2), "en") for d in row if d.month == 2]
    leap = [d for row in monthgrid.weeks((2028, 2), "en") for d in row if d.month == 2]
    assert len(common) == 28 and len(leap) == 29
    assert date(2028, 2, 29) in leap and date(2028, 3, 1) not in leap


def test_a_february_that_fits_four_weeks_shows_four_rows():
    # 1 February 2027 is a Monday: four whole Monday-first weeks, five Sunday-first.
    assert len(monthgrid.weeks((2027, 2), "de")) == 4
    assert len(monthgrid.weeks((2027, 2), "en")) == 5


def test_the_neighbouring_days_come_from_the_months_next_door():
    rows = monthgrid.weeks((2026, 12), "en")  # 1 December 2026 is a Tuesday; 31 December a Thursday
    assert rows[0][0] == date(2026, 11, 29) and rows[-1][-1] == date(2027, 1, 2)


def test_shifting_months_crosses_year_ends():
    assert monthgrid.shift((2026, 12), 1) == (2027, 1)
    assert monthgrid.shift((2027, 1), -1) == (2026, 12)
    assert monthgrid.shift((2026, 10), -12) == (2025, 10)
    assert monthgrid.shift((2026, 10), 24) == (2028, 10)


def test_the_calendar_opens_twelve_months_back_and_twenty_four_forward():
    assert monthgrid.allowed(TODAY) == ((2025, 10), (2028, 10))
    assert monthgrid.clamp((2025, 10), TODAY) == (2025, 10)
    assert monthgrid.clamp((2028, 10), TODAY) == (2028, 10)
    assert monthgrid.clamp((2025, 9), TODAY) == (2025, 10)
    assert monthgrid.clamp((2028, 11), TODAY) == (2028, 10)
    assert monthgrid.clamp((1990, 5), TODAY) == (2025, 10)
    assert monthgrid.clamp((2099, 1), TODAY) == (2028, 10)
    assert monthgrid.clamp((2027, 3), TODAY) == (2027, 3)


@pytest.mark.parametrize(
    "text", ["", None, "x", "2026-13", "2026-00", "0000-05", "20266-01", "2026-5"]
)
def test_a_bad_month_is_not_parsed(text):
    assert monthgrid.parse_month(text) is None


@pytest.mark.parametrize(
    "text", ["", None, "x", "2026-02-30", "2027-02-29", "2026-13-01", "2026-1-1"]
)
def test_a_bad_day_is_not_parsed(text):
    assert monthgrid.parse_day(text) is None


def test_good_values_are_parsed():
    assert monthgrid.parse_month("2026-11") == (2026, 11)
    assert monthgrid.parse_day("2028-02-29") == date(2028, 2, 29)


def test_links_keep_the_filter_and_the_view():
    assert monthgrid.query((2026, 11)) == "?month=2026-11"
    assert (
        monthgrid.query((2026, 11), date(2026, 11, 3), True)
        == "?month=2026-11&day=2026-11-03&mine=1"
    )
    assert monthgrid.query((2026, 11), None, False, "list") == "?month=2026-11&view=list"


def test_weekday_names_follow_the_active_language_and_week_start():
    english = monthgrid.headings("en")
    assert [str(full) for full, _short in english][:2] == ["Sunday", "Monday"]
    german = monthgrid.headings("de")
    assert [str(full) for full, _short in german][-1] == "Sunday"
    for code in ("he", "ar"):
        with translation.override(code):
            names = [str(full) for full, _short in monthgrid.headings()]
            assert names[0] == str(dates.WEEKDAYS[6])  # Sunday first, in this language
        assert not names[0].isascii() and len(set(names)) == 7


def test_a_cell_names_its_date_and_count_aloud():
    day = date(2026, 11, 3)
    assert monthgrid.label(day, 2) == "Tuesday 3 November 2026, 2 volunteer days"
    assert monthgrid.label(day, 1) == "Tuesday 3 November 2026, 1 volunteer day"
    assert monthgrid.label(day, 0) == "Tuesday 3 November 2026, no volunteer days"


def event(title, cancelled=False):
    return SimpleNamespace(title=title, is_cancelled=cancelled)


def test_each_cell_knows_today_the_chosen_date_its_count_and_its_link():
    found = {
        date(2026, 10, 19): [event("A"), event("B"), event("C"), event("Gone", True)],
        date(2026, 10, 31): [event("Late")],
        date(2026, 9, 30): [event("Neighbour")],
        date(2026, 10, 20): [event("Only cancelled", True)],
    }
    rows = monthgrid.grid((2026, 10), found, TODAY, date(2026, 10, 31), mine=True, language="en")
    cells = {cell.day: cell for row in rows for cell in row}
    today = cells[TODAY]
    assert today.is_today and today.current == "date" and today.in_month
    assert (today.count, today.titles, today.more) == (3, ["A", "B"], 1)
    assert list(today.dots) == [0, 1, 2] and today.label.endswith("3 volunteer days")
    assert cells[date(2026, 10, 20)].count == 0  # a cancelled day is not counted
    chosen = cells[date(2026, 10, 31)]
    assert chosen.is_selected and chosen.current == "true" and not chosen.is_today
    assert chosen.url == "?month=2026-10&day=2026-10-31&mine=1#day-panel"
    neighbour = cells[date(2026, 9, 30)]
    assert not neighbour.in_month and neighbour.count == 1
    assert neighbour.url == "?month=2026-09&day=2026-09-30&mine=1#day-panel"
    assert cells[date(2026, 10, 21)].current == ""


def test_dates_in_a_month_the_calendar_does_not_open_are_not_links():
    rows = monthgrid.grid((2028, 10), {}, TODAY, None, mine=False, language="en")
    cells = {cell.day: cell for row in rows for cell in row}
    assert cells[date(2028, 10, 31)].url and cells[date(2028, 11, 1)].url is None
    low = monthgrid.grid((2025, 10), {}, TODAY, None, mine=False, language="en")
    assert {cell.day: cell for row in low for cell in row}[date(2025, 9, 30)].url is None
