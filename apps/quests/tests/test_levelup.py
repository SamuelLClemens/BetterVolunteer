"""GM1 level-up moment: the level held, the day it was reached, the perk it unlocked, the celebration page, and a share card that only a switch (and never a minor) shows."""

from datetime import timedelta

from django.urls import reverse

from apps.hours.models import HourEntry
from apps.levels import ladder
from apps.quests import days, levelup, minors

from .conftest import NOW, TODAY, ago, hour

FIRST = ladder.get(1).minutes


def held(user):
    return levelup.current(days.rows(user), TODAY)


def test_no_fruit_level_yet_means_no_level_up(volunteer, org):
    hour(volunteer, org, ago(1), minutes=FIRST - 1)
    assert held(volunteer) is None


def test_the_level_is_held_with_its_day_and_its_perk(volunteer, org):
    hour(volunteer, org, ago(5), minutes=FIRST, decided=NOW - timedelta(days=3))
    found = held(volunteer)
    assert found.level.number == 1 and found.recent
    assert found.reached_on == TODAY - timedelta(days=3)
    assert found.tier.level.number == 1


def test_it_stays_recent_for_fourteen_days_and_then_stops(volunteer, org):
    hour(volunteer, org, ago(30), minutes=FIRST, decided=NOW - timedelta(days=14))
    assert held(volunteer).recent
    HourEntry.objects.filter(user=volunteer).delete()
    hour(volunteer, org, ago(30), minutes=FIRST, decided=NOW - timedelta(days=15))
    assert not held(volunteer).recent


def test_a_higher_level_replaces_the_lower_one_with_its_own_day(volunteer, org):
    second = ladder.get(2).minutes - FIRST
    hour(volunteer, org, ago(40), minutes=FIRST, decided=NOW - timedelta(days=30))
    hour(volunteer, org, ago(2), minutes=second, decided=NOW - timedelta(days=1))
    found = held(volunteer)
    assert found.level.number == 2 and found.reached_on == TODAY - timedelta(days=1)


def test_the_page_celebrates_and_shows_the_perk_and_no_share_by_default(client, volunteer, org):
    hour(volunteer, org, ago(1), minutes=FIRST)
    client.force_login(volunteer)
    response = client.get(reverse("quests:level_up"))
    page = response.content.decode()
    assert response.status_code == 200
    assert f"You reached {ladder.get(1).fruit_name} level" in page
    assert "The perk now unlocked" in page and "Discount on a purchase" in page
    assert "Share it" not in page and response.context["share"] is None


def test_a_member_without_a_fruit_level_is_sent_to_the_public_ladder(client, volunteer):
    client.force_login(volunteer)
    response = client.get(reverse("quests:level_up"))
    assert response.status_code == 302 and response.url == reverse("pages:levels")


def test_the_share_card_shows_when_its_switch_is_on_and_names_nobody(
    client, volunteer, org, set_quests
):
    set_quests(share_enabled=True)
    hour(volunteer, org, ago(1), minutes=FIRST)
    client.force_login(volunteer)
    response = client.get(reverse("quests:level_up"))
    card = response.context["share"]
    assert "Share it" in response.content.decode()
    assert card["whatsapp"].startswith("https://wa.me/?text=") and card["email"].startswith(
        "mailto:"
    )
    assert ladder.get(1).fruit_name in card["text"]
    for private in filter(None, (volunteer.email, volunteer.display_name, str(FIRST // 60))):
        assert private not in card["text"]


def test_a_minor_sees_none_of_it_while_the_minors_switch_is_off(client, volunteer, monkeypatch):
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    client.force_login(volunteer)
    for name in ("quests:index", "quests:passport", "quests:causes", "quests:level_up"):
        assert client.get(reverse(name)).status_code == 404
    assert "Your quests" not in client.get(reverse("home:index")).content.decode()


def test_a_minor_gets_the_pages_but_never_a_share_card_once_minors_are_allowed(
    client, volunteer, org, monkeypatch, set_quests
):
    set_quests(minors_enabled=True, share_enabled=True)
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    hour(volunteer, org, ago(1), minutes=FIRST)
    client.force_login(volunteer)
    assert client.get(reverse("quests:index")).status_code == 200
    response = client.get(reverse("quests:level_up"))
    assert response.status_code == 200 and response.context["share"] is None
    assert not minors.may_share(volunteer)


def test_an_adult_may_share_only_with_the_switch_on(volunteer, set_quests):
    assert not minors.may_share(volunteer)
    set_quests(share_enabled=True)
    assert minors.may_share(volunteer)
