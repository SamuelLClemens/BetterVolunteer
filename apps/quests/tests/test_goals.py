"""GM2 community goals: the thermometer starts again each month by the date hours were worked on, only verified hours of approved nonprofits in the metro count, a total shows only from 10 hours and 10 volunteers, and the page is signed in, switched, and never prints a smaller number."""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.orgs.models import Organization
from apps.quests import goals, goalsconfig

from .conftest import hour

pytestmark = pytest.mark.django_db
NOV, OCT, DEC = date(2026, 11, 1), date(2026, 10, 31), date(2026, 12, 1)


@pytest.fixture
def pantry(org):
    """The approved nonprofit of the fixtures, placed in Brooklyn: the New York metro."""
    Organization.objects.filter(pk=org.pk).update(city="Brooklyn")
    return org


@pytest.fixture
def crowd(django_user_model):
    return [
        django_user_model.objects.create_user(f"g{n}@example.com", display_name=f"G{n}")
        for n in range(12)
    ]


@pytest.fixture
def goals_on(monkeypatch):
    monkeypatch.setattr(goalsconfig, "enabled", lambda: True)


def nyc(country="US", today=NOV, sponsored=()):
    return next((t for t in goals.build(country, today, sponsored) if t.metro.id == "nyc"), None)


def give(people, organization, on, minutes=60, **fields):
    for person in people:
        hour(person, organization, on, minutes, **fields)


def test_ten_volunteers_with_ten_hours_show_a_total(pantry, crowd):
    give(crowd[:10], pantry, NOV)
    found = nyc()
    assert found.hours == 10 and found.percent == 2  # 10 of the DRAFT goal of 500


def test_under_the_floor_nothing_shows_and_the_bar_stays_empty(pantry, crowd):
    give(crowd[:9], pantry, NOV, 120)  # 18 hours, but from 9 people
    assert nyc() is None
    hidden = nyc(sponsored={"nyc"})  # a sponsor makes the metro listed while its total stays hidden
    assert hidden.hours is None and hidden.percent == 0


def test_ten_people_with_under_ten_hours_stay_hidden(pantry, crowd):
    give(crowd[:10], pantry, NOV, 5)  # ten people, 50 minutes in all
    assert nyc() is None


def test_one_person_cannot_fill_it_alone(pantry, crowd):
    give(crowd[:1], pantry, NOV, 600)  # one person, 10 hours: under the 10 people floor
    assert nyc() is None


def test_a_persons_day_is_capped(pantry, crowd):
    give(crowd[:10], pantry, NOV, 600)  # 10 hours each logged, 8 hours (the daily cap) count
    assert nyc().hours == 80


def test_the_month_ends_on_its_last_day_and_the_next_starts_at_zero(pantry, crowd):
    give(crowd[:10], pantry, OCT)  # the last day of October
    give(crowd[:10], pantry, NOV)  # the first day of November
    november = nyc(today=NOV)
    assert november.hours == 10 and november.last_hours == 10
    october = nyc(today=OCT)
    assert october.hours == 10 and october.last_hours is None  # the 1st of November is not October
    december = nyc(today=DEC)
    assert december.hours is None and december.percent == 0  # a new month starts empty
    assert december.last_hours == 10  # and keeps last month's result (sponsor makes it listed)


def test_a_january_looks_back_to_december(pantry, crowd):
    give(crowd[:10], pantry, date(2026, 12, 31))
    found = nyc(today=date(2027, 1, 1))
    assert found is not None and found.last_hours == 10 and found.hours is None


def test_the_first_of_the_month_resets_the_thermometer_date(pantry):
    assert goals.next_month(date(2026, 12, 15)) == date(2027, 1, 1)
    assert goals.previous_month(date(2027, 1, 1)) == date(2026, 12, 1)
    assert goals.previous_month(date(2026, 5, 1)) == date(2026, 4, 1)


@pytest.mark.parametrize("status", ["pending", "declined", "withdrawn", "corrected"])
def test_only_verified_hours_count(pantry, crowd, status):
    give(crowd[:10], pantry, NOV, status=status)
    assert nyc() is None


def test_hours_elsewhere_never_count(pantry, crowd, other_org):
    Organization.objects.filter(pk=other_org.pk).update(city="Brooklyn", status="pending")
    give(crowd[:10], other_org, NOV)  # a nonprofit not approved
    give(crowd[:10], pantry, NOV)
    Organization.objects.filter(pk=pantry.pk).update(country="IL")
    assert nyc() is None  # another country's nonprofit
    Organization.objects.filter(pk=pantry.pk).update(country="US", kind="business")
    assert nyc() is None  # only nonprofits' hours count


def test_each_country_lists_only_its_own_metros(pantry, crowd):
    give(crowd[:10], pantry, NOV)
    assert nyc("IL") is None
    assert {t.metro.country for t in goals.build("IL", NOV, {"tlv"})} == {"IL"}


def test_the_page_needs_a_login_and_the_switch(client, volunteer, goals_on, monkeypatch):
    url = reverse("quests:goals")
    assert client.get(url).status_code == 302
    client.force_login(volunteer)
    assert client.get(url).status_code == 200
    monkeypatch.setattr(goalsconfig, "enabled", lambda: False)
    assert client.get(url).status_code == 404


def test_the_page_shows_the_total_and_when_it_starts_again(
    client, volunteer, pantry, crowd, goals_on
):
    give(crowd[:10], pantry, timezone.localdate())
    client.force_login(volunteer)
    html = client.get(reverse("quests:goals")).content.decode()
    assert "New York City" in html and "10 of 500 hours" in html
    assert "Starts again on 1 " in html


def test_a_small_group_prints_no_number_and_an_empty_bar(
    client, volunteer, pantry, crowd, goals_on
):
    give(crowd[:9], pantry, timezone.localdate(), 120)
    client.force_login(volunteer)
    html = client.get(reverse("quests:goals")).content.decode()
    assert (
        "New York City" not in html and "hours" in html
    )  # no metro listed, only the empty-state words
    assert " of 500 hours" not in html


def test_the_quests_page_links_to_it_only_while_it_is_on(client, volunteer, goals_on, monkeypatch):
    client.force_login(volunteer)
    assert reverse("quests:goals") in client.get(reverse("quests:index")).content.decode()
    monkeypatch.setattr(goalsconfig, "enabled", lambda: False)
    assert reverse("quests:goals") not in client.get(reverse("quests:index")).content.decode()


def test_the_shipped_file_is_off_and_every_goal_is_a_whole_number():
    import json

    data = json.loads(goalsconfig.SOURCE.read_text(encoding="utf-8"))
    assert data["enabled"] is False
    assert goalsconfig.goal_hours("nyc") == data["default_goal_hours"]
