"""CS4: Israel's Find offers "Not on Shabbat or holidays": Saturdays, Friday from the hour in data/countries/il/holidays.json, each day of rest and the evening before it are left out, judged on the venue's clock from the start and the end; an ongoing role stays; the United States does not get the choice; the weekend and the distances come from the country files."""

from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from apps.core import country

from .fd1 import TEL_AVIV, at, counts, day, titles

pytestmark = pytest.mark.django_db
JERUSALEM = "Asia/Jerusalem"
SATURDAY, FRIDAY, SUNDAY, TUESDAY, WEDNESDAY = 6, 5, 7, 2, 3


def get(client, market="IL", **query):
    client.cookies["bv_market"] = market
    return client.get(reverse("nearme:find"), query)


def make(org, title, weekday, hour, hours=3, start=None, **fields):
    start = start or at(JERUSALEM, weekday, hour)
    return day(
        org,
        title,
        ["food"],
        country="IL",
        city="Tel Aviv",
        timezone=JERUSALEM,
        pin=TEL_AVIV,
        starts_at=start,
        ends_at=start + timedelta(hours=hours),
        **fields,
    )


@pytest.fixture
def week(cities, on):
    org = cities["telaviv"]
    make(org, "Sunday morning", SUNDAY, 10)
    make(org, "Friday morning", FRIDAY, 9)  # ends at 12:00
    make(org, "Friday afternoon", FRIDAY, 14)  # ends at 17:00, after Shabbat's hour
    make(org, "Friday evening", FRIDAY, 18)
    make(org, "Saturday morning", SATURDAY, 10)
    make(org, "Ongoing role", SUNDAY, 10, ongoing=True)
    return org


def test_israel_offers_the_choice_and_it_leaves_out_shabbat(client, week):
    page = get(client, dow="rest")
    assert set(titles(page)) == {"Sunday morning", "Friday morning", "Ongoing role"}
    assert counts(page, "dow") == {"weekday": 1, "weekend": 4, "rest": 3}
    assert "Not on Shabbat or holidays" in page.content.decode()
    assert (
        "Leaves out Saturdays and holidays" in page.content.decode()
        and "16:00" in page.content.decode()
    )


def test_the_other_choices_are_unchanged_and_the_hint_shows_only_when_chosen(client, week):
    page = get(client)
    assert "Leaves out Saturdays" not in page.content.decode()
    assert "Friday morning" in titles(get(client, dow="weekend"))
    assert "Sunday morning" in titles(get(client, dow="weekday"))


def test_the_united_states_does_not_get_the_choice(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at("America/Chicago", 6, 10))
    page = get(client, "US", dow="rest")
    assert set(counts(page, "dow")) <= {
        "weekday",
        "weekend",
    }  # a choice with no result is left out (BV-FIND2)
    assert titles(page) == ["Austin pantry"]  # an unknown value is dropped, so nothing is narrowed
    assert "Not on Shabbat" not in page.content.decode()


def test_a_day_of_rest_and_the_evening_before_it_are_left_out(client, week, monkeypatch):
    made = week
    # The days around the holiday come from the holiday's own date: at() counts each weekday forward
    # from today, so on a Wednesday "the Tuesday" would fall after the holiday instead of before it.
    holiday_start = at(JERUSALEM, WEDNESDAY, 10).astimezone(ZoneInfo(JERUSALEM))
    holiday = holiday_start.date()
    eve = holiday_start - timedelta(days=1)
    rest = country.rest("IL")
    monkeypatch.setattr(country, "rest", lambda code: country.Rest(rest.weekly, 16, (holiday,)))
    make(made, "Holiday morning", WEDNESDAY, 10)
    make(made, "Holiday eve morning", TUESDAY, 10, start=eve)
    make(made, "Holiday eve evening", TUESDAY, 17, start=eve.replace(hour=17))
    make(made, "Day after", WEDNESDAY + 1, 10, start=holiday_start + timedelta(days=1))
    names = set(titles(get(client, dow="rest")))
    assert {"Holiday eve morning", "Day after", "Sunday morning"} <= names
    assert names.isdisjoint({"Holiday morning", "Holiday eve evening", "Saturday morning"})


def test_the_filter_reads_the_hour_from_the_file(client, week, monkeypatch):
    rest = country.rest("IL")
    monkeypatch.setattr(country, "rest", lambda code: country.Rest(rest.weekly, 19, ()))
    names = set(titles(get(client, dow="rest")))
    assert (
        "Friday afternoon" in names and "Friday evening" not in names
    )  # evening starts at 19:00 now
    assert "Leaves out Saturdays and holidays" in get(client, dow="rest").content.decode()


def test_the_weekend_and_the_distances_come_from_the_country_files(client, week, monkeypatch):
    assert country.weekend("IL") == (5, 6)
    monkeypatch.setattr(country, "weekend", lambda code: (7,))  # Sunday only
    assert set(titles(get(client, dow="weekend"))) == {"Sunday morning"}
    page = get(client)
    assert page.context["find"].unit == country.distance("IL").unit == "km"
