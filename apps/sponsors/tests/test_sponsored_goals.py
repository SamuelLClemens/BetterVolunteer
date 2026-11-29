"""Sponsored community goals (GM2): the rules staff meet when they record one, who may be shown it, and that a metro's thermometer names its sponsor under the word Sponsored (also while its total is hidden)."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from apps.quests import goalsconfig, minors
from apps.sponsors import config, sponsored
from apps.sponsors.models import AdFreeMembership, SponsoredItem

from .conftest import sponsor

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()
LINE = '<span class="chip">Sponsored</span> <a href="/en/o/corner-shop/" rel="sponsored">by Corner Shop</a>'


def goal(business, metro="nyc", **fields):
    values = {
        "business": business,
        "kind": "goal",
        "metro": metro,
        "starts_on": TODAY,
        "ends_on": TODAY,
        "active": True,
    }
    return SponsoredItem(**{**values, **fields})


def refused(thing):
    with pytest.raises(ValidationError) as caught:
        thing.full_clean()
    return caught.value.message_dict


@pytest.fixture
def goals_on(monkeypatch):
    monkeypatch.setattr(goalsconfig, "enabled", lambda: True)


@pytest.fixture
def goals_sponsored(sponsored_switch):
    sponsored_switch(ads_enabled=True, sponsored_goals_enabled=True)


def page(client, member):
    client.force_login(member)
    return client.get(reverse("quests:goals")).content.decode()


def test_a_business_may_sponsor_a_metro_of_its_own_country(shop):
    goal(shop).full_clean()  # the business of the fixtures is in the United States
    assert refused(goal(shop, metro="tlv")).get("metro")  # an Israeli metro
    assert refused(goal(shop, metro="")).get("metro")
    assert refused(goal(shop, metro="nowhere")).get("metro")


def test_a_nonprofit_cannot_sponsor_a_goal(org):
    assert refused(goal(org)).get("business")


def test_only_an_approved_business_can_be_live(pending_shop):
    assert refused(goal(pending_shop)).get("active")


def test_a_metro_has_one_live_sponsor_and_the_database_agrees(shop, second_shop):
    sponsor(shop, "goal", "nyc")
    assert refused(goal(second_shop)).get("active")
    with pytest.raises(IntegrityError), transaction.atomic():
        SponsoredItem.objects.create(
            business=second_shop,
            kind="goal",
            metro="nyc",
            starts_on=TODAY,
            ends_on=TODAY,
            active=True,
        )
    sponsor(second_shop, "goal", "chi")  # another metro is free


def test_the_database_refuses_a_goal_without_its_metro_and_a_day_with_one(shop, org):
    from apps.events.tests.conftest import make_day

    base = {"business": shop, "starts_on": TODAY, "ends_on": TODAY}
    for bad in (
        {"kind": "goal", "metro": ""},
        {"kind": "goal", "metro": "nyc", "quest": "giving-tuesday"},
        {"kind": "quest", "quest": "giving-tuesday", "metro": "nyc"},
        {"kind": "day", "event": make_day(org), "metro": "nyc"},
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            SponsoredItem.objects.create(**base, **bad)


def test_a_stray_target_is_dropped_so_one_form_serves_every_kind(shop, org):
    from apps.events.tests.conftest import make_day

    stray = goal(shop, event=make_day(org), quest="giving-tuesday")
    stray.full_clean()
    assert stray.event is None and stray.quest == "" and stray.metro == "nyc"


def test_a_goal_needs_its_own_switch_and_the_slots_switch(sponsored_switch):
    sponsored_switch(ads_enabled=True, sponsored_days_enabled=True, sponsored_quests_enabled=True)
    assert not sponsored.may_show(None, "goal")  # the days and quests switches do not open it
    sponsored_switch(sponsored_goals_enabled=True)
    assert not sponsored.may_show(None, "goal")  # without Sponsored slots
    sponsored_switch(ads_enabled=True, sponsored_goals_enabled=True)
    assert sponsored.may_show(None, "goal")
    assert not sponsored.may_show(None, "day") and not sponsored.may_show(None, "quest")


def test_the_sandbox_waives_only_the_slots_switch_for_a_goal(sponsored_switch, settings):
    sponsored_switch(sponsored_goals_enabled=True)
    settings.BV_SANDBOX = True
    assert sponsored.may_show(None, "goal")
    sponsored_switch()
    assert not sponsored.may_show(None, "goal")  # never without its own switch


def seen_by(member, metro="nyc"):
    request = RequestFactory().get("/")
    request.user = member
    return sponsored.for_goal(request, metro)


def test_a_signed_in_adult_is_shown_it(shop, goals_sponsored, stranger):
    sponsor(shop, "goal", "nyc")
    assert seen_by(stranger) is not None
    assert seen_by(stranger, "chi") is None  # another metro has none


def test_a_minor_is_never_shown_it(shop, goals_sponsored, stranger, monkeypatch):
    sponsor(shop, "goal", "nyc")
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    assert seen_by(stranger) is None


def test_an_ad_free_member_is_never_shown_it(shop, goals_sponsored, stranger):
    sponsor(shop, "goal", "nyc")
    AdFreeMembership.objects.create(user=stranger)
    assert seen_by(stranger) is None


def test_only_a_sponsor_inside_its_dates_and_of_its_own_kind_is_live(shop, goals_sponsored):
    row = sponsor(shop, "goal", "nyc")
    assert sponsored.live("goal", TODAY) == {"nyc": row}
    assert sponsored.live("quest", TODAY) == {} and sponsored.live("day", TODAY) == {}
    assert sponsored.live("goal", TODAY + timedelta(days=60)) == {}  # after its last day
    assert sponsored.live("goal", TODAY - timedelta(days=5)) == {}  # before its first


def test_the_thermometer_names_its_sponsor_under_the_word_sponsored(
    client, stranger, shop, goals_on, goals_sponsored
):
    sponsor(shop, "goal", "nyc")
    html = page(client, stranger)
    assert "New York City" in html  # listed for its sponsor although its total is hidden
    assert LINE in html and html.count('rel="sponsored"') == 1
    start = html.index('rel="sponsored"')
    assert html[:start].endswith(
        '<span class="chip">Sponsored</span> <a href="/en/o/corner-shop/" '
    )
    assert " of 500 hours" not in html  # the hidden total stays hidden


def test_no_sponsor_line_while_the_switch_is_off(
    client, stranger, shop, goals_on, sponsored_switch
):
    sponsor(shop, "goal", "nyc")
    sponsored_switch(ads_enabled=True)  # sponsored_goals_enabled stays off
    assert "Sponsored" not in page(client, stranger)


def test_the_shipped_switch_is_off():
    import json

    data = json.loads(config.SOURCE.read_text(encoding="utf-8"))
    assert data["sponsored_goals_enabled"] is False
    assert replace(config.Switches()).sponsored_goals_enabled is False
