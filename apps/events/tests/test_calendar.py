"""Calendar tests, on the Month view of the Find page (FD1 took the calendar over; `/calendar/` redirects, see test_fd1_pages): the grid for an empty month and a busy one, a chosen date, the List view, Mine, out-of-range months and week starts."""

import re
from datetime import UTC, date, datetime, timedelta

import pytest
from django.utils import dates, timezone, translation

from apps.events import monthgrid, services

from .conftest import make_day

PAGE = "/en/find/"
BASE = {"tab": "opportunities", "view": "month"}

pytestmark = pytest.mark.usefixtures("noon")


def cal(client, params=None, **extra):
    """The Month view of Find with these parameters."""
    return client.get(PAGE, {**BASE, **(params or {})}, **extra)


def this_month():
    today = timezone.localdate()
    return today.year, today.month


def at(month, day, hour=9):
    """A start time in UTC on this date (Jerusalem is two or three hours ahead, so the date holds)."""
    return datetime(month[0], month[1], day, hour, 0, tzinfo=UTC)


def next_month():
    return monthgrid.shift(this_month(), 1)


def panel(html):
    """The part of the page beneath the grid."""
    return html[html.index('id="day-panel"') :]


def cells(html):
    return re.findall(r'<td class="cal-cell[^"]*">', html)


def test_an_empty_month_still_shows_every_date_under_weekday_headings(client, db):
    month = next_month()
    html = cal(client, {"month": monthgrid.query(month)[7:]}).content.decode()
    assert html.count('<th scope="col">') == 7 and "<table" in html
    last = (date(month[0] + month[1] // 12, month[1] % 12 + 1, 1) - timedelta(days=1)).day
    for number in range(1, last + 1):
        spoken = f'aria-label="{monthgrid.label(date(*month, number), 0)}'
        assert (
            f'{spoken}"' in html or f"{spoken}. " in html
        )  # a holiday's name may follow (package D)
    assert len(cells(html)) % 7 == 0 and len(cells(html)) >= last
    assert "No volunteer days are listed this month" in panel(html)
    assert "See the list of opportunities" in html and "Post a volunteer day" not in html
    assert 'href="/en/nonprofits/"' in html  # a next step for people who run a nonprofit


def test_the_month_heading_and_the_controls(client, db):
    html = cal(client).content.decode()
    today = timezone.localdate()
    assert f"{dates.MONTHS[today.month]} {today.year}" in html
    assert 'rel="prev"' in html and 'rel="next"' in html and ">Today<" in html
    assert 'aria-current="true">Month<' in html and ">List<" in html and ">Mine<" not in html


def test_today_is_marked_once_and_the_current_month_is_the_default(client, db):
    html = cal(client).content.decode()
    assert html.count("is-today") == 1 and html.count('aria-current="date"') == 1
    two_ahead = monthgrid.shift(
        this_month(), 2
    )  # next month's grid can show today's week (a Sunday start)
    other = cal(client, {"month": monthgrid.query(two_ahead)[7:]}).content.decode()
    assert "is-today" not in other and 'aria-current="date"' not in other


def test_a_month_with_days_shows_counts_and_titles_in_the_cells(client, org):
    month = next_month()
    make_day(org, title="Morning pantry", starts_at=at(month, 10))
    make_day(org, title="Evening cleanup", starts_at=at(month, 10, 15))
    make_day(org, title="Third shift", starts_at=at(month, 10, 17))
    make_day(org, title="Solo day", starts_at=at(month, 12))
    html = cal(client, {"month": monthgrid.query(month)[7:]}).content.decode()
    assert (
        monthgrid.label(date(*month, 10), 3) in html
        and monthgrid.label(date(*month, 12), 1) in html
    )
    assert "Morning pantry" in html and "Evening cleanup" in html and "+1 more" in html
    assert "Third shift" not in html  # only the first two titles fit a cell
    assert html.count('class="cal-dot"') == 4  # three on the busy date (the most shown) and one
    assert "Choose a date" in panel(html) and "4 volunteer days this month" in panel(html)


def test_choosing_a_date_lists_that_dates_days_beneath_the_grid(client, org):
    month = next_month()
    mine = make_day(org, title="Chosen day", starts_at=at(month, 10))
    make_day(org, title="Next day", starts_at=at(month, 11))
    url = f"{PAGE}?tab=opportunities&view=month&month={month[0]:04d}-{month[1]:02d}&day={month[0]:04d}-{month[1]:02d}-10"
    html = client.get(url).content.decode()
    assert f'href="/en/opportunities/{mine.pk}/"' in panel(html)
    assert "Chosen day" in panel(html) and "Next day" not in panel(html)
    assert html.count("is-selected") == 1 and 'aria-current="true"' in html


def test_an_empty_date_has_a_friendly_state_and_the_grid_still_renders(client, db):
    month = next_month()
    html = client.get(
        f"{PAGE}?tab=opportunities&view=month&month={month[0]:04d}-{month[1]:02d}&day={month[0]:04d}-{month[1]:02d}-05"
    ).content.decode()
    assert "No volunteer days on" in panel(html) and "<table" in html
    assert "See the list of opportunities" in panel(html)


def test_a_date_alone_opens_its_month_and_a_date_of_another_month_is_ignored(client, org):
    month = next_month()
    make_day(org, title="Chosen day", starts_at=at(month, 10))
    day = f"{month[0]:04d}-{month[1]:02d}-10"
    html = cal(client, {"day": day}).content.decode()
    assert "Chosen day" in panel(html) and f"{dates.MONTHS[month[1]]} {month[0]}" in html
    current = this_month()
    stray = cal(
        client, {"month": f"{current[0]:04d}-{current[1]:02d}", "day": day}
    ).content.decode()
    assert "is-selected" not in stray and "Chosen day" not in panel(stray)


def test_the_neighbouring_days_that_fill_the_weeks_are_muted_and_show_their_days(client, org):
    month = this_month()
    shown = monthgrid.weeks(month, "en")
    edge = shown[0][0] if shown[0][0].month != month[1] else shown[-1][-1]
    if edge.month == month[1]:  # the month fills its weeks exactly: nothing to show
        pytest.skip("this month has no neighbouring days in English")
    make_day(
        org,
        title="Spill over",
        starts_at=datetime.combine(edge, datetime.min.time(), tzinfo=UTC) + timedelta(hours=9),
    )
    html = cal(client).content.decode()
    assert "is-outside" in html and "Spill over" in html
    assert monthgrid.label(edge, 1) in html


def test_a_late_start_lands_on_the_venues_own_date(client, org):
    month = next_month()
    make_day(
        org, title="After midnight", starts_at=at(month, 10, 22)
    )  # 00:00 or 01:00 on the 11th in Jerusalem
    html = cal(client, {"month": monthgrid.query(month)[7:]}).content.decode()
    assert monthgrid.label(date(*month, 11), 1) in html
    assert monthgrid.label(date(*month, 10), 0) in html


def test_a_cancelled_day_is_not_counted_but_the_date_still_lists_it(client, org):
    month = next_month()
    make_day(org, title="Called off", starts_at=at(month, 10), status="cancelled")
    key = f"{month[0]:04d}-{month[1]:02d}"
    grid = cal(client, {"month": key}).content.decode()
    assert monthgrid.label(date(*month, 10), 0) in grid
    chosen = cal(client, {"month": key, "day": f"{key}-10"}).content.decode()
    assert "Called off" in panel(chosen) and "Cancelled" in panel(chosen)


def test_a_day_of_an_unapproved_organisation_is_not_on_the_calendar(client, pending_org):
    month = next_month()
    make_day(pending_org, title="Hidden", starts_at=at(month, 10))
    html = cal(client, {"month": monthgrid.query(month)[7:]}).content.decode()
    assert "Hidden" not in html and monthgrid.label(date(*month, 10), 0) in html


def test_the_month_view_links_to_the_list_of_the_same_filters(client, org):
    month = next_month()
    make_day(org, title="Agenda day", starts_at=at(month, 10))
    html = cal(client, {"month": monthgrid.query(month)[7:]}).content.decode()
    assert 'aria-current="true">Month<' in html and ">List<" in html
    listed = client.get(PAGE, {"tab": "opportunities"}).content.decode()
    assert (
        "Agenda day" in listed and "<table" not in listed and 'aria-current="true">List<' in listed
    )


def test_mine_filters_the_grid_and_the_list_and_keeps_the_filter_in_every_link(
    client, org, volunteer
):
    month = next_month()
    key = f"{month[0]:04d}-{month[1]:02d}"
    joined = make_day(org, title="Mine day", starts_at=at(month, 10))
    make_day(org, title="Other day", starts_at=at(month, 12))
    services.join(volunteer, joined)
    assert "Other day" in cal(client, {"month": key}).content.decode()
    client.force_login(volunteer)
    html = cal(client, {"month": key, "mine": "1"}).content.decode()
    assert "Mine day" in html and "Other day" not in html
    assert (
        'aria-current="true">Mine<' in html
        and f"?month={key}&amp;day={key}-10&amp;mine=1&amp;tab=opportunities&amp;view=month#day-panel"
        in html
    )
    assert "mine=1" in re.search(r'<a href="([^"]*)" rel="next"', html)[1]
    empty = cal(client, {"month": monthgrid.query(monthgrid.shift(month, 1))[7:], "mine": "1"})
    assert "You have no volunteer days this month" in empty.content.decode()


def test_anonymous_mine_is_ignored(client, org, day):
    html = cal(client, {"mine": "1"}).content.decode()
    assert ">Mine<" not in html and "?month=" in html
    assert "&amp;mine=1&amp;tab" not in html  # no month link carries it


def test_an_organiser_is_offered_posting_a_day(client, org, owner, volunteer):
    month = next_month()
    key = monthgrid.query(month)[7:]
    client.force_login(volunteer)
    assert "Post a volunteer day" not in cal(client, {"month": key}).content.decode()
    client.force_login(owner)
    html = cal(client, {"month": key}).content.decode()
    assert f'href="/en/o/{org.slug}/manage/days/new/"' in html and "Run a nonprofit?" not in html


@pytest.mark.parametrize(
    "junk", ["", "x", "2026-13", "99999-01", "2026-5", "2026-05-01", "0000-01"]
)
def test_a_bad_month_shows_the_current_one(client, db, junk):
    response = cal(client, {"month": junk})
    assert response.status_code == 200
    today = timezone.localdate()
    assert f"{dates.MONTHS[today.month]} {today.year}" in response.content.decode()


def test_a_bad_view_or_date_falls_back_to_the_month_grid(client, db):
    html = cal(client, {"day": "2026-02-30"}).content.decode()
    assert "<table" in html and "is-selected" not in html
    assert "<table" not in cal(client, {"view": "x"}).content.decode()  # a bad view is the list


def test_a_month_outside_the_range_goes_to_the_nearest_allowed_one(client, db):
    first, last = monthgrid.allowed(timezone.localdate())
    early = cal(client, {"month": "1990-05", "mine": "1"})
    assert early.status_code == 302
    assert early["Location"] == f"{PAGE}{monthgrid.query(first, None, False, extra=BASE)}"
    late = cal(client, {"month": "2099-01", "day": "2099-01-05"})
    assert late.status_code == 302
    assert late["Location"] == f"{PAGE}{monthgrid.query(last, extra=BASE)}"
    before = monthgrid.shift(first, -1)
    assert cal(client, {"month": monthgrid.query(before)[7:]}).status_code == 302
    assert cal(client, {"day": "2099-01-05"}).status_code == 302


def test_a_redirected_month_keeps_mine_for_a_signed_in_person(client, volunteer):
    client.force_login(volunteer)
    first, _last = monthgrid.allowed(timezone.localdate())
    response = cal(client, {"month": "1990-05", "mine": "1"})
    assert response["Location"] == f"{PAGE}{monthgrid.query(first, None, True, extra=BASE)}"


def test_the_first_and_last_months_open_without_a_link_past_the_edge(client, db):
    first, last = monthgrid.allowed(timezone.localdate())
    early = cal(client, {"month": monthgrid.query(first)[7:]})
    assert early.status_code == 200 and 'rel="prev"' not in early.content.decode()
    assert 'rel="next"' in early.content.decode()
    late = cal(client, {"month": monthgrid.query(last)[7:]})
    assert late.status_code == 200 and 'rel="next"' not in late.content.decode()
    assert 'rel="prev"' in late.content.decode()


def first_heading(html):
    return re.search(
        r'<th scope="col"><span aria-hidden="true">[^<]*</span><span class="visually-hidden">([^<]*)</span>',
        html,
    )[1]


@pytest.mark.parametrize(
    "code", ["en", "he", "ar", "hi", "ru", "es", "fr", "pt-br", "de", "zh-hans"]
)
def test_the_week_starts_on_the_countrys_day_whatever_the_language(client, db, code):
    """CS4: the grid follows the country's week (data/countries/<cc>/country.json: Sunday in both), not the language's."""
    html = client.get(f"/{code}/find/", BASE).content.decode()
    with translation.override(code):
        assert first_heading(html) == str(dates.WEEKDAYS[6])


@pytest.mark.parametrize("code", ["he", "ar"])
def test_the_grid_lays_out_right_to_left_with_translated_names(client, db, code):
    html = client.get(f"/{code}/find/", BASE).content.decode()
    assert f'<html lang="{code}" dir="rtl">' in html and 'class="cal"' in html
    assert not first_heading(html).isascii()


def test_the_page_uses_no_inline_style_or_script(client, org):
    month = next_month()
    make_day(org, title="Any day", starts_at=at(month, 10))
    html = cal(client, {"month": monthgrid.query(month)[7:]}).content.decode()
    assert " style=" not in html and "<script" not in html.replace("<script src=", "")
