"""The calendar's filters on the Find page (FD1 took the calendar over): cause, place, need, length and time of day as GET parameters; the market only; kept across months in the Month view; the empty state; the form works without JavaScript."""

import re
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.events import calfilter
from apps.events.models import EventCause

from .conftest import make_day

PAGE = "/en/find/"
AUSTIN = {"latitude": Decimal("30.267200"), "longitude": Decimal("-97.743100")}
DALLAS = {"latitude": Decimal("32.776700"), "longitude": Decimal("-96.797000"), "city": "Dallas"}


@pytest.fixture(autouse=True)
def early_in_the_month(monkeypatch):
    """The `days` fixture puts its days on the 25th of the month, so on the real clock eight tests failed from the 25th to the end of every month (the days were already past). The clock stands on the 10th, noon UTC, of the real month instead."""
    real = timezone.now()
    now = real.replace(day=10, hour=12, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: now)


def month_text():
    today = timezone.localdate()
    return f"{today.year:04d}-{today.month:02d}"


def start(hour, day=15):
    today = timezone.localdate()
    return datetime(today.year, today.month, day, hour, 0, tzinfo=UTC)


def titles(client, **params):
    """The page and the titles of its results (not the offers shown when there are none)."""
    response = client.get(PAGE, {"tab": "opportunities", **params})
    return response.content.decode(), [card.event.title for card in response.context["page"].cards]


@pytest.fixture
def days(org):
    """Three upcoming days in Austin or Dallas that differ in cause, need, length and time."""
    today = timezone.localdate()
    hours = {"Pantry": 9, "River": 14, "Night": 19}
    made = {}
    for name, hour in hours.items():
        made[name] = make_day(
            org,
            title=name,
            starts_at=datetime(today.year, today.month, 25, hour - 3, 0, tzinfo=UTC),
            ends_at=datetime(
                today.year,
                today.month,
                25,
                hour - 3 + {"Pantry": 2, "River": 3, "Night": 6}[name],
                0,
                tzinfo=UTC,
            ),
            **(DALLAS if name == "Night" else AUSTIN),
        )
    EventCause.objects.create(event=made["Pantry"], cause="food")
    EventCause.objects.create(event=made["River"], cause="environment")
    made["Pantry"].need, made["River"].need, made["Night"].need = "general", "physical", "people"
    for event in made.values():
        event.save()
    return made


def test_no_filter_lists_every_day(client, days):
    assert titles(client)[1] == ["Pantry", "River", "Night"]


def test_filter_by_cause(client, days):
    assert titles(client, cause="food")[1] == ["Pantry"]


def test_filter_by_need(client, days):
    assert titles(client, need="physical")[1] == ["River"]


def test_filter_by_length(client, days):
    assert titles(client, length="short")[1] == ["Pantry"]
    assert titles(client, length="half")[1] == ["River"]
    assert titles(client, length="long")[1] == ["Night"]


def test_filter_by_time_of_day_on_the_venues_clock(client, days):
    assert titles(client, part="morning")[1] == ["Pantry"]
    assert titles(client, part="afternoon")[1] == ["River"]
    assert titles(client, part="evening")[1] == ["Night"]


def test_filter_by_distance_from_a_typed_zip_or_city(client, days):
    assert titles(client, near="Austin, TX", within="25")[1] == ["Pantry", "River"]
    assert titles(client, near="78701", within="25")[1] == ["Pantry", "River"]  # a US ZIP
    assert titles(client, near="Austin", within="50")[1] == ["Pantry", "River"]  # Dallas is far
    assert titles(client, near="Dallas", within="25")[1] == ["Night"]


def test_filters_combine(client, days):
    assert titles(client, near="Austin", need="physical", part="afternoon")[1] == ["River"]
    assert titles(client, near="Austin", need="people")[1] == []


def test_an_unknown_place_is_said_and_does_not_hide_days(client, days):
    html, found = titles(client, near="Nowhereville")
    assert found == ["Pantry", "River", "Night"]
    assert "We could not find that place" in html


def test_a_value_that_is_not_offered_is_ignored(client, days):
    assert titles(client, cause="nope", need="x", length="y", part="z", within="999")[1] == [
        "Pantry",
        "River",
        "Night",
    ]


def test_the_visitor_never_sees_the_other_country(client, org, days):
    make_day(
        org,
        title="Haifa",
        country="IL",
        city="Haifa",
        **{"latitude": Decimal("32.79"), "longitude": Decimal("34.99")},
        starts_at=start(9, 26),
    )
    assert (
        ">Haifa<"
        not in client.get(PAGE, {"tab": "opportunities", "near": "Haifa"}).content.decode()
    )
    israeli = client.get(
        PAGE,
        {"tab": "opportunities", "near": "Austin"},
        HTTP_ACCEPT_LANGUAGE="he-IL",
    ).content.decode()
    assert ">Pantry<" not in israeli  # an Israeli visitor's list holds no US day


def test_the_browser_position_is_ignored(client, days):
    assert titles(client, lat="30.2672", lng="-97.7431")[1] == ["Pantry", "River", "Night"]


def test_filters_persist_across_month_navigation_and_views(client, days):
    html = client.get(
        PAGE,
        {
            "tab": "opportunities",
            "view": "month",
            "month": month_text(),
            "cause": "food",
            "need": "general",
            "near": "Austin",
            "within": "10",
        },
    ).content.decode()
    link = re.search(r'<a href="([^"]*)" rel="next"', html).group(1)
    for kept in ("cause=food", "need=general", "near=Austin", "within=10", "view=month"):
        assert kept in link
    assert 'name="cause"' in html and 'name="month"' in html  # the form sends the month back
    assert 'name="view" value="month"' in html


def test_grid_counts_follow_the_filters(client, days):
    html = client.get(
        PAGE, {"tab": "opportunities", "view": "month", "month": month_text(), "cause": "food"}
    ).content.decode()
    assert "1 volunteer day this month" in html


def test_an_empty_result_names_the_filters_to_relax(client, days):
    html, found = titles(client, cause="food", need="people")
    assert found == []
    assert "No opportunity matches all your filters" in html
    assert "Remove the filter: Interest" in html and "Remove the filter: What the day asks" in html
    assert "Clear all filters" in html


def test_the_form_is_plain_html_with_no_script(client, days):
    html = client.get(PAGE, {"tab": "opportunities"}).content.decode()
    start = html.index('class="filters find-form"')
    form = html[start : html.index("</form>", start)]
    assert 'method="get"' in form and "<script" not in form and "style=" not in form


def test_hebrew_renders_right_to_left_with_the_filters(client, days):
    html = client.get("/he/find/", {"tab": "opportunities"}).content.decode()
    assert 'dir="rtl"' in html and 'class="filters find-form"' in html


def test_length_and_part_helpers(days):
    assert (
        calfilter.length_of(days["Night"]) == "long"
        and calfilter.part_of(days["Night"]) == "evening"
    )


def test_the_day_form_offers_need_and_the_page_shows_it(client, days):
    page = client.get(days["Pantry"].get_absolute_url()).content.decode()
    assert "No experience needed" in page
