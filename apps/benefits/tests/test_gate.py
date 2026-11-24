"""The eligibility gate (G5): benefits-safe members never see gift cards; only Active members whose hours are not under review, at the offer's level and inside its area receive a unit; higher levels come first and every level gets a turn; with the engine off nothing is given or listed."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.benefits import engine, gate
from apps.hours.models import HourAudit, HourEntry
from apps.levels.tests.conftest import give_hours
from apps.orgs import services as orgs
from apps.sponsors.tests.conftest import BUSINESS

from .conftest import DAY0, NOON, days

pytestmark = pytest.mark.django_db


def released(offer, when=NOON):
    engine.release(offer, when)
    offer.refresh_from_db()
    return offer


def test_benefits_safe_members_never_see_gift_cards(engine_on, make_offer, members):
    safe, other = members(2)
    gate.set_benefits_safe(safe, True)
    card = released(make_offer(kind="gift_card", title="Gift card", value_per_unit=20))
    item = released(make_offer(title="Free coffee"))
    assert gate.offers_for(safe, "US", NOON) == [item]
    assert set(gate.offers_for(other, "US", NOON)) == {card, item}
    assert engine.reserve(safe, card, NOON) == (None, "benefits_safe")
    assert engine.allocate(card, NOON, [safe]) == 0
    gate.set_benefits_safe(safe, False)  # their own choice, both ways
    assert card in gate.offers_for(safe, "US", NOON)


def test_a_member_who_is_not_active_gets_nothing(engine_on, make_offer, members, org):
    (short,) = members(1, hours=7)
    (lapsed,) = members(1, hours=0)
    give_hours(lapsed, org, 20, first_day=400)  # verified, but outside the 365-day window
    offer = released(make_offer())
    for person in (short, lapsed):
        assert engine.reserve(person, offer, NOON) == (None, "not_active")
        assert gate.offers_for(person, "US", NOON) == []


def test_hours_under_review_hold_benefits_back(engine_on, make_offer, members, org):
    (vera,) = members(1)
    offer = released(make_offer())
    flagged = HourEntry.objects.create(
        user=vera, org=org, worked_on=DAY0.date(), minutes=60, status="pending"
    )
    HourAudit.objects.create(entry=flagged, actor=None, action="flagged", note="Left the area")
    assert engine.reserve(vera, offer, NOON) == (None, "under_review")
    flagged.status, flagged.decided_at = "verified", timezone.now()  # a person decided
    flagged.save(update_fields=["status", "decided_at"])
    assert engine.reserve(vera, offer, NOON)[1] == ""


def test_a_level_below_the_offers_minimum_gets_nothing(engine_on, make_offer, members):
    (low,) = members(1, hours=8)  # level 1
    (high,) = members(1, hours=60)  # level 4
    offer = released(make_offer(min_level=4))
    assert engine.reserve(low, offer, NOON) == (None, "level")
    assert engine.reserve(high, offer, NOON)[1] == ""


def test_only_members_whose_home_or_last_volunteer_area_is_inside(
    engine_on, make_offer, members, shop_owner
):
    (brooklyn,) = members(1, city="Brooklyn")  # home in the New York metro
    (austin,) = members(1)  # home and hours in Austin
    (helper,) = members(1)
    pantry = {**BUSINESS, "kind": "nonprofit", "name": "Queens Pantry", "city": "Queens, NY"}
    nyc_org = orgs.register(shop_owner, pantry)
    orgs.review(nyc_org, "approved", None)
    give_hours(helper, nyc_org, 2, first_day=0)  # their latest verified day was in Queens
    (telaviv,) = members(1, city="Tel Aviv", country="IL", name="il")
    offer = released(make_offer(metro="nyc", units=30))  # three units released today
    assert engine.reserve(brooklyn, offer, NOON)[1] == ""
    assert engine.reserve(helper, offer, NOON)[1] == ""
    assert engine.reserve(austin, offer, NOON) == (None, "area")
    whole_country = released(make_offer(title="Everywhere"))
    assert engine.reserve(austin, whole_country, NOON)[1] == ""
    assert engine.reserve(telaviv, offer, NOON) == (None, "area")


def test_a_business_team_never_receives_its_own_units(engine_on, make_offer, admin_user, org):
    admin_user.country = "US"
    admin_user.save(update_fields=["country"])
    give_hours(admin_user, org, 8)  # Adam is Active, and Corner Shop's admin
    offer = released(make_offer())
    assert engine.reserve(admin_user, offer, NOON) == (None, "own_business")
    assert gate.offers_for(admin_user, "US", NOON) == []


def test_for_you_lists_only_the_market_it_is_asked_for(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = released(make_offer())
    assert gate.offers_for(vera, "US", NOON) == [offer]
    assert gate.offers_for(vera, "IL", NOON) == []  # M1: never the other country's list


def standing(early_hours):
    return SimpleNamespace(early_hours=early_hours)


def test_higher_levels_receive_first_and_every_level_gets_a_turn():
    week = SimpleNamespace(starts_at=DAY0, ends_at=DAY0 + timedelta(days=10))
    assert gate.widest_early_hours() == 72  # data/rewards.json levels 18 to 20
    assert gate.opens_for(standing(72), week) == DAY0
    assert gate.opens_for(standing(24), week) == DAY0 + timedelta(hours=48)
    assert gate.opens_for(standing(0), week) == DAY0 + timedelta(hours=72)
    short = SimpleNamespace(starts_at=DAY0, ends_at=DAY0 + timedelta(days=2))
    assert gate.opens_for(standing(0), short) == DAY0 + timedelta(days=1)  # half the span


def test_a_member_without_early_access_waits_for_their_turn(engine_on, make_offer, members):
    (vera,) = members(1)  # level 1: no early access
    offer = released(make_offer(starts_at=DAY0, ends_at=DAY0 + timedelta(days=10)), days(0, 1))
    assert engine.reserve(vera, offer, days(2)) == (None, "early_access")
    assert engine.reserve(vera, offer, days(3, 0))[1] == ""


def test_with_the_engine_off_nothing_is_given_or_listed(switch, engine_on, make_offer, members):
    (vera,) = members(1)
    offer = released(make_offer())
    hold, _why = engine.reserve(vera, offer, NOON)
    assert engine.claim(vera, hold, NOON) == (True, "")
    switch(enabled=False)
    assert engine.reserve(vera, offer, NOON) == (None, "off")
    assert gate.offers_for(vera, "US", NOON) == [] and gate.held_for(vera, NOON) == []
    assert gate.vouchers_for(vera, NOON) == [hold]  # a claimed unit stays the member's
    assert engine.run(NOON) == {
        "on": False,
        "expired": 0,
        "returned": 0,
        "released": 0,
        "held": 0,
        "pooled": 0,
    }
