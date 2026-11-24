"""The allocation engine (G5): the best-ranked members receive the units, a held unit not claimed in 72 hours returns to the pool and goes to the next member, unused units return to the business, only the business's team records a use, and the daily run is safe to repeat."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command

from apps.benefits import engine, gate, inventory, ledger
from apps.levels.tests.conftest import give_hours
from apps.orgs.models import Membership

from .conftest import DAY0, NOON

pytestmark = pytest.mark.django_db
HOLD = timedelta(hours=72)


def released(offer, when=NOON):
    engine.release(offer, when)
    offer.refresh_from_db()
    return offer


def test_the_best_ranked_members_receive_the_units(engine_on, make_offer, members):
    busy, steady, newer = members(3, hours=8)
    (veteran,) = members(1, hours=60)  # the higher level, but fewer recent hours than busy
    (thanked,) = members(1, hours=60)  # already received a benefit lately
    earlier = released(make_offer(title="Earlier"))
    engine.claim_offer(thanked, earlier, NOON)
    give_hours(busy, busy.hour_entries.first().org, 70, first_day=12)  # most recent minutes
    offer = released(make_offer(units=30))  # three units released today
    assert engine.allocate(offer, NOON, [newer, thanked, veteran, steady, busy]) == 3
    held = list(offer.reservations.order_by("pk").values_list("member", flat=True))
    assert held == [busy.pk, veteran.pk, steady.pk]  # fewest received, most hours, level, account
    assert thanked.pk not in held and newer.pk not in held


def test_a_held_unit_not_claimed_in_72_hours_returns_to_the_pool(engine_on, make_offer, members):
    first, second = members(2)
    offer = released(make_offer())
    assert engine.allocate(offer, NOON, [first, second]) == 1
    hold = offer.reservations.get()
    assert hold.member == first and hold.expires_at == NOON + HOLD
    assert engine.expire(NOON + HOLD - timedelta(seconds=1)) == 0
    assert engine.expire(NOON + HOLD) == 1
    offer.refresh_from_db()
    hold.refresh_from_db()
    assert (offer.pool, offer.held, hold.state) == (1, 0, "expired")
    assert engine.claim(first, hold, NOON + HOLD) == (False, "expired")
    assert engine.allocate(offer, NOON + HOLD, [first, second]) == 1  # the next member's turn
    assert offer.reservations.get(state="held").member == second
    assert ledger.audit() == {}


def test_a_hold_never_outlasts_its_offer(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = released(make_offer(ends_at=DAY0 + timedelta(days=1)))
    hold, _why = engine.reserve(vera, offer, NOON)
    assert hold.expires_at == offer.ends_at


def test_claimed_units_not_used_in_time_return_to_the_business(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = released(make_offer(units=10))
    hold, _why = engine.claim_offer(vera, offer, NOON)
    assert engine.close(offer.use_by - timedelta(seconds=1)) == 9  # the stock and pool at the end
    assert engine.close(offer.use_by) == 1
    hold.refresh_from_db()
    offer.refresh_from_db()
    assert hold.state == "returned"
    assert (offer.returned, offer.claimed, offer.stock, offer.pool) == (10, 0, 0, 0)
    assert ledger.audit() == {}


def test_a_withdrawn_offer_gives_back_stock_and_pool_and_keeps_held_units(
    engine_on, make_offer, members, shop_owner
):
    (vera,) = members(1)
    offer = released(make_offer(units=30))
    hold, _why = engine.reserve(vera, offer, NOON)
    inventory.withdraw(shop_owner, offer)
    assert engine.close(NOON) == 29
    assert engine.claim(vera, hold, NOON) == (True, "")  # a held unit stays the member's
    assert engine.reserve(vera, offer, NOON)[1] == "not_live"
    assert gate.offers_for(vera, "US", NOON) == []
    assert ledger.audit() == {}


def test_only_the_business_team_records_a_use_and_never_their_own(
    engine_on, make_offer, members, staff_user, stranger
):
    (vera,) = members(1)
    offer = released(make_offer())
    hold, _why = engine.claim_offer(vera, offer, NOON)
    assert engine.redeem(stranger, hold, NOON) == (False, "not_team")
    assert engine.redeem(vera, hold, NOON) == (False, "not_team")
    assert engine.redeem(staff_user, hold, offer.use_by) == (False, "too_late")
    assert engine.redeem(staff_user, hold, NOON) == (True, "")  # Sam is on Corner Shop's staff
    assert engine.redeem(staff_user, hold, NOON) == (False, "redeemed")
    offer.refresh_from_db()
    assert (offer.redeemed, offer.claimed) == (1, 0)


def test_a_team_member_cannot_record_their_own_unit(engine_on, make_offer, members, shop):
    (vera,) = members(1)
    offer = released(make_offer())
    hold, _why = engine.claim_offer(vera, offer, NOON)
    Membership.objects.create(org=shop, user=vera, role="staff")  # she joined the team later
    assert engine.redeem(vera, hold, NOON) == (False, "own")


def test_a_member_claims_only_a_unit_held_for_them(engine_on, make_offer, members):
    vera, walt = members(2)
    offer = released(make_offer())
    hold, _why = engine.reserve(vera, offer, NOON)
    assert engine.claim(walt, hold, NOON) == (False, "not_yours")
    assert engine.claim_offer(vera, offer, NOON)[0] == hold  # the held unit, not a second one
    hold.refresh_from_db()
    assert hold.state == "claimed" and offer.reservations.count() == 1


def test_the_daily_run_releases_holds_and_is_safe_to_repeat(engine_on, make_offer, members):
    people = members(3)
    offer = make_offer(units=30)
    assert engine.run(NOON) == {
        "on": True,
        "expired": 0,
        "returned": 0,
        "released": 3,
        "held": 3,
        "pooled": 0,
    }
    again = engine.run(NOON + timedelta(hours=2))
    assert (again["released"], again["held"]) == (0, 0)
    assert set(offer.reservations.values_list("member", flat=True)) == {p.pk for p in people}
    assert ledger.audit() == {}


def test_the_daily_command_says_when_the_engine_is_off_and_checks_the_ledger(make_offer):
    make_offer()
    out = StringIO()
    call_command("allocate_benefits", stdout=out)
    text = out.getvalue()
    assert "Benefits are off" in text and "released 0, held 0" in text
    assert "Ledger replay matches every offer." in text
