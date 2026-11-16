"""Demand insight (NP2 part 2): counts of members near a nonprofit who follow its causes or hold the skills its roles need. Counts only, never under the floor, never names, the team alone, and off until its switch is on."""

import json

import pytest
from django.urls import reverse

from apps.events.models import Role, RoleSkill
from apps.events.tests.conftest import make_day, make_user
from apps.nearme.models import OrgCause, SavedSearch
from apps.orgs.models import Organization
from apps.profiles.models import MemberSkill
from apps.volunteers import config, demand

from .conftest import with_settings


@pytest.fixture
def demand_on(monkeypatch):
    with_settings(monkeypatch, demand_enabled=True)


@pytest.fixture
def nyc(org):
    """The nonprofit sits in the New York City metro, and chose the food cause."""
    org.country, org.city = "US", "Brooklyn, NY"
    org.save(update_fields=["country", "city"])
    OrgCause.objects.create(org=org, cause="food")
    return org


def neighbours(django_user_model, count, city="Queens, NY", country="US", prefix="near"):
    people = []
    for number in range(count):
        user = make_user(django_user_model, f"{prefix}{number}")
        user.city, user.country = city, country
        user.save(update_fields=["city", "country"])
        people.append(user)
    return people


def follow(user, cause="food", country="US"):
    SavedSearch.objects.create(user=user, country=country, query=f"cause={cause}")


def declare(user, skill="teamwork"):
    MemberSkill.objects.create(user=user, skill=skill)


def ask_for(org, skill="teamwork"):
    role = Role.objects.create(event=make_day(org), name="Setup")
    RoleSkill.objects.create(role=role, skill=skill, required=True)


def page(slug):
    return reverse("volunteers:demand", args=[slug])


def test_the_page_is_404_while_the_switch_is_off(client, nyc, owner):
    client.force_login(owner)
    assert client.get(page(nyc.slug)).status_code == 404


def test_only_the_team_of_a_nonprofit_reads_it(
    client, nyc, owner, volunteer, stranger, rival, demand_on
):
    assert client.get(page(nyc.slug)).status_code == 302
    for user in (volunteer, stranger, rival.memberships.first().user):
        client.force_login(user)
        assert client.get(page(nyc.slug)).status_code == 404
    client.force_login(owner)
    assert client.get(page(nyc.slug)).status_code == 200
    Organization.objects.filter(pk=nyc.pk).update(kind="business")
    assert client.get(page(nyc.slug)).status_code == 404


def test_a_count_shows_from_ten_people_and_never_below(
    django_user_model, client, nyc, owner, demand_on
):
    client.force_login(owner)
    for user in neighbours(django_user_model, 9):
        follow(user)
    assert demand.insight(nyc).followers is None
    html = client.get(page(nyc.slug)).content.decode()
    assert 'team-figure">9<' not in html and "Too few to show yet." in html
    follow(neighbours(django_user_model, 1, prefix="tenth")[0])
    assert demand.insight(nyc).followers == 10
    assert '<p class="team-figure">10</p>' in client.get(page(nyc.slug)).content.decode()


def test_the_floor_never_goes_below_ten(monkeypatch, tmp_path):
    source = tmp_path / "volunteers.json"
    shipped = json.loads(config.SOURCE.read_text(encoding="utf-8"))
    source.write_text(json.dumps({**shipped, "demand_min_people": 3}), encoding="utf-8")
    monkeypatch.setattr(config, "SOURCE", source)
    config.settings.cache_clear()
    try:
        assert config.settings().demand_min_people == 10
    finally:
        config.settings.cache_clear()


def test_only_members_of_the_same_metro_and_country_count(django_user_model, nyc):
    for user in neighbours(django_user_model, 10, city="Chicago, IL", prefix="far"):
        follow(user)
    for user in neighbours(django_user_model, 10, country="IL", prefix="abroad"):
        follow(user, country="IL")
    assert demand.insight(nyc).followers is None


def test_members_who_hold_a_needed_skill_count_once(django_user_model, nyc):
    ask_for(nyc)
    for user in neighbours(django_user_model, 10):
        declare(user)
        declare(user, "kindness")
    for user in neighbours(django_user_model, 10, city="Chicago, IL", prefix="far"):
        declare(user)
    result = demand.insight(nyc)
    assert result.skills == ("teamwork",) and result.skilled == 10


def test_the_page_shows_counts_and_no_names(django_user_model, client, nyc, owner, demand_on):
    for user in neighbours(django_user_model, 10, prefix="zelda"):
        follow(user)
    client.force_login(owner)
    html = client.get(page(nyc.slug)).content.decode()
    assert '<p class="team-figure">10</p>' in html and "zelda" not in html


def test_a_city_in_no_launch_area_gets_no_count(client, nyc, owner, demand_on):
    nyc.city = "Smalltown, XX"
    nyc.save(update_fields=["city"])
    client.force_login(owner)
    assert "not in a launch area" in client.get(page(nyc.slug)).content.decode()
