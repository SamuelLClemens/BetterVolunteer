"""Search tests: words, cause, city, date window and places left (on each venue's own clock), the cap, and bad values."""

from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.events import search
from apps.events.models import EventCause, SignUp

from .conftest import FAR, make_day

pytestmark = pytest.mark.django_db

# 01:30 on 14 May in Jerusalem (UTC+3) but 18:30 on 13 May in New York (UTC-4): the two clocks disagree on "today".
NOW = datetime(2035, 5, 13, 22, 30, tzinfo=UTC)


def titles(**params):
    return [day.title for day in search.run(params).days]


def with_cause(day, slug):
    EventCause.objects.create(event=day, cause=slug)
    return day


def test_no_filters_lists_open_days_soonest_first(org, pending_org):
    make_day(org, title="Later", starts_at=timezone.now() + timedelta(days=9))
    make_day(org, title="Sooner")
    make_day(org, title="Cancelled", status="cancelled")
    make_day(org, title="Over", starts_at=timezone.now() - timedelta(days=3))
    make_day(pending_org, title="Unapproved")
    result = search.run({})
    assert [day.title for day in result.days] == ["Sooner", "Later"]
    assert result.total == 2
    assert not result.active


def test_words_match_title_organization_venue_city_and_cause(org):
    make_day(org, title="Pantry shift", venue_name="Maple Hall", city="Haifa")
    with_cause(make_day(org, title="Beach walk"), "environment")
    assert titles(q="MAPLE") == ["Pantry shift"]
    assert titles(q="haifa") == ["Pantry shift"]
    assert titles(q=org.name.split()[0]) == ["Pantry shift", "Beach walk"]
    assert titles(q="environment") == ["Beach walk"]  # the cause's label, not its slug


def test_every_word_must_match(org):
    make_day(org, title="Pantry shift", venue_name="Maple Hall")
    make_day(org, title="Pantry sort", venue_name="Oak Hall")
    assert titles(q="pantry maple") == ["Pantry shift"]
    assert titles(q="pantry zzz") == []


def test_words_work_in_hebrew_and_ignore_case(org):
    make_day(org, title="חלוקת אוכל", city="תל אביב")
    make_day(org, title="Pantry shift")
    assert titles(q="אוכל") == ["חלוקת אוכל"]
    assert titles(q="תל") == ["חלוקת אוכל"]
    assert titles(q="PANTRY") == ["Pantry shift"]


def test_cause_filter_and_an_unknown_cause_is_ignored(org):
    with_cause(make_day(org, title="Food day"), "food")
    with_cause(make_day(org, title="Tree day"), "environment")
    assert titles(cause="food") == ["Food day"]
    assert titles(cause="not-a-cause") == ["Food day", "Tree day"]


def test_city_filter_treats_spellings_in_different_case_as_one_city(org):
    make_day(org, title="Austin day", city="Austin")
    make_day(org, title="Lower day", city="austin")
    make_day(org, title="Haifa day", city="Haifa")
    make_day(org, title="No city", city="")
    assert titles(place="Austin") == ["Austin day", "Lower day"]
    assert titles(place="Atlantis") == [
        "Austin day",
        "Lower day",
        "Haifa day",
        "No city",
    ]  # not offered: ignored


def test_the_city_choices_are_the_cities_that_have_days(org):
    make_day(org, city="Haifa")
    make_day(org, city="Austin")
    make_day(org, city="")
    make_day(org, city="Austin", status="cancelled")
    choices = [value for value, _label in search.run({}).form.fields["place"].choices]
    assert choices == ["", "Austin", "Haifa"]


def test_date_windows_follow_each_venues_own_clock(org, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)
    make_day(org, title="Jerusalem today", starts_at=FAR)  # 14 May there, though 13 May in UTC
    make_day(
        org,
        title="New York today",
        timezone="America/New_York",
        starts_at=datetime(2035, 5, 14, 3, 0, tzinfo=UTC),  # 23:00 on 13 May there
    )
    make_day(
        org, title="Under way", starts_at=NOW - timedelta(hours=1), ends_at=NOW + timedelta(hours=2)
    )
    make_day(org, title="Tomorrow", starts_at=datetime(2035, 5, 14, 22, 0, tzinfo=UTC))
    make_day(org, title="In six days", starts_at=datetime(2035, 5, 20, 7, 0, tzinfo=UTC))
    make_day(org, title="In a month", starts_at=datetime(2035, 6, 12, 7, 0, tzinfo=UTC))
    make_day(org, title="Later", starts_at=datetime(2035, 6, 20, 7, 0, tzinfo=UTC))
    assert sorted(titles(when="today")) == ["Jerusalem today", "New York today", "Under way"]
    assert sorted(titles(when="week")) == sorted(
        ["Jerusalem today", "New York today", "Under way", "Tomorrow", "In six days"]
    )
    assert "In a month" in titles(when="month")
    assert "Later" not in titles(when="month")
    assert "Later" in titles(when="")


def test_only_days_with_places_left(org, volunteer):
    full = make_day(org, title="Full", capacity=1)
    SignUp.objects.create(event=full, user=volunteer)
    make_day(org, title="Room", capacity=5)
    make_day(org, title="No limit")
    assert titles(spots="on") == ["Room", "No limit"]
    assert titles() == ["Full", "Room", "No limit"]


def test_filters_combine(org):
    with_cause(make_day(org, title="Pantry shift", city="Austin"), "food")
    with_cause(make_day(org, title="Pantry sort", city="Haifa"), "food")
    with_cause(make_day(org, title="Beach walk", city="Austin"), "environment")
    assert titles(cause="food", place="Austin") == ["Pantry shift"]
    assert titles(q="pantry", place="Haifa") == ["Pantry sort"]
    assert search.run({"cause": "food"}).active


def test_a_long_result_is_capped_and_says_so(org, monkeypatch):
    monkeypatch.setattr(search, "MAX_SHOWN", 2)
    for number in range(3):
        make_day(org, title=f"Day {number}", starts_at=timezone.now() + timedelta(days=number + 1))
    result = search.run({})
    assert [day.title for day in result.days] == ["Day 0", "Day 1"]
    assert (result.total, result.known, result.capped) == (3, 3, True)


def test_bad_values_are_ignored_not_errors(org):
    make_day(org, title="Only day")
    assert titles(when="someday", q="x" * 200, cause="<script>", place="Nowhere") == ["Only day"]
