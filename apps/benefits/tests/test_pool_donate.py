"""Donating to the Community Pool (G6): a member gives a unit held for them to the pool, another member is held it later, a hold nobody claims goes back to the pool and its donor's unit is a donated unit again, units nobody used return to the business when the offer ends (also with the switch off), a donor never gets their own unit, the saved Donate my benefits choices are honoured, and the ledger replays to the balances after every step."""

from datetime import timedelta

import pytest

from apps.benefits import engine, gate, ledger, pool
from apps.benefits.models import Reservation
from apps.rewards.models import BenefitChoice

from .conftest import DAY0, NOON, donated_unit, released

pytestmark = pytest.mark.django_db
HOLD = timedelta(hours=72)


def test_a_member_donates_a_unit_held_for_them(pool_on, make_offer, members):
    (vera,) = members(1)
    offer = released(make_offer())
    hold, _why = engine.reserve(vera, offer, NOON)
    assert pool.donate(vera, hold, NOON, actor=vera) == (True, "")
    offer.refresh_from_db()
    hold.refresh_from_db()
    assert (offer.held, offer.donated, hold.state) == (0, 1, "donated")
    line = offer.ledger.get(kind="donated")
    assert (line.source, line.target, line.actor) == ("held", "donated", vera)
    assert ledger.audit() == {}


def test_the_donate_button_holds_and_donates_in_one_step_and_uses_up_the_limit(
    pool_on, make_offer, members
):
    (vera,) = members(1)
    offer = released(make_offer(units=30))
    hold, why = pool.donate_offer(vera, offer, NOON)
    assert why == "" and hold.state == "donated"
    offer.refresh_from_db()
    assert (offer.pool, offer.donated) == (2, 1)
    assert engine.claim_offer(vera, offer, NOON) == (None, "offer_limit")  # the gift counts
    assert ledger.audit() == {}


def test_a_member_who_is_not_active_cannot_donate_either(pool_on, make_offer, members):
    (idle,) = members(1, hours=0)
    offer = released(make_offer())
    assert pool.donate_offer(idle, offer, NOON) == (None, "not_active")
    assert offer.reservations.count() == 0


def test_with_the_pool_switch_off_nothing_is_donated(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = released(make_offer())
    hold, _why = engine.reserve(vera, offer, NOON)
    assert pool.donate(vera, hold, NOON) == (False, "pool_off")
    assert pool.donate_offer(vera, offer, NOON) == (None, "pool_off")
    offer.refresh_from_db()
    assert (offer.held, offer.donated) == (1, 0) and offer.reservations.count() == 1


@pytest.mark.parametrize("case", ["not_yours", "expired", "claimed"])
def test_a_unit_that_is_not_the_members_to_give_is_refused(pool_on, make_offer, members, case):
    vera, walt = members(2)
    offer = released(make_offer())
    hold, _why = engine.reserve(vera, offer, NOON)
    when = NOON + HOLD if case == "expired" else NOON
    if case == "claimed":
        engine.claim(vera, hold, NOON)
    who = walt if case == "not_yours" else vera
    assert pool.donate(who, hold, when) == (False, case)
    offer.refresh_from_db()
    assert offer.donated == 0 and ledger.audit() == {}


def test_a_donated_unit_goes_to_another_member_and_the_donors_unit_is_passed_on(
    pool_on, make_offer, members
):
    (vera,) = members(1, hours=60)  # a higher level: more than one claim a month
    (walt,) = members(1)
    offer = released(make_offer(units=30, per_member_limit=2))
    gift = donated_unit(vera, offer)
    assert engine.reserve(vera, offer, NOON, source="donated") == (None, "own_donation")
    assert pool.allocate_pool(offer, NOON, [vera, walt]) == 1  # vera is skipped, walt is held it
    mine = Reservation.objects.get(member=walt)
    gift.refresh_from_db()
    offer.refresh_from_db()
    assert mine.donor_unit == gift and (gift.state, mine.state) == ("passed", "held")
    assert (offer.donated, offer.held) == (0, 1)
    assert offer.ledger.filter(kind="reserved", source="donated").count() == 1
    assert engine.claim(walt, mine, NOON) == (True, "")
    assert pool.donations(vera) == pool.Donations(waiting=0, given=0, helped=1, back=0)
    assert ledger.audit() == {}


def test_a_hold_nobody_claims_goes_back_to_the_pool_and_on_to_the_next_member(
    pool_on, make_offer, members
):
    vera, walt, xena = members(3)
    offer = released(make_offer(units=30))
    gift = donated_unit(vera, offer)
    assert pool.allocate_pool(offer, NOON, [walt]) == 1
    assert engine.expire(NOON + HOLD) == 1
    offer.refresh_from_db()
    gift.refresh_from_db()
    assert (offer.donated, offer.held, offer.pool) == (1, 0, 2) and gift.state == "donated"
    assert pool.donations(vera).waiting == 1 and ledger.audit() == {}
    assert pool.allocate_pool(offer, NOON + HOLD, [walt, xena]) == 1  # walt let it lapse
    assert Reservation.objects.filter(member=xena).count() == 1 and ledger.audit() == {}


def test_units_nobody_used_return_to_the_business_when_the_offer_ends_even_with_the_pool_off(
    pool_on, switch, make_offer, members
):
    (vera,) = members(1)
    offer = released(make_offer(units=2, per_member_limit=2, ends_at=DAY0 + timedelta(days=1)))
    gift = donated_unit(vera, offer)
    switch(enabled=True, pool_enabled=False)  # nothing new is donated, what was donated is not lost
    assert engine.close(DAY0 + timedelta(days=1, hours=1)) == 2  # the free unit and the donated one
    offer.refresh_from_db()
    gift.refresh_from_db()
    assert (offer.returned, offer.donated, offer.pool, gift.state) == (2, 0, 0, "lapsed")
    assert pool.donations(vera).back == 1 and ledger.audit() == {}


def test_the_saved_donate_my_benefits_switch_is_honoured_by_the_daily_run(
    pool_on, make_offer, members
):
    vera, walt = members(2)
    from apps.rewards import choices

    choices.set_switch(vera, True)
    offer = released(make_offer(units=30))
    assert engine.allocate(offer, NOON, [vera]) == 1
    offer.refresh_from_db()
    assert Reservation.objects.get(member=vera).state == "donated" and offer.donated == 1
    assert engine.allocate(offer, NOON, [walt]) == 1  # a member without the switch is simply held
    assert Reservation.objects.get(member=walt).state == "held" and ledger.audit() == {}


def test_a_members_own_pick_for_their_level_beats_the_switch_and_the_pool_switch_beats_both(
    pool_on, switch, make_offer, members
):
    vera, walt = members(2)
    from apps.rewards import choices

    choices.set_switch(vera, True)
    choices.set_switch(walt, True)
    assert gate.standing(vera, NOON).level == 1
    BenefitChoice.objects.create(user=vera, level=1, choice="claim")
    offer = released(make_offer(units=30))
    engine.allocate(offer, NOON, [vera])
    assert Reservation.objects.get(member=vera).state == "held"  # her pick was Claim
    switch(enabled=True, pool_enabled=False)
    engine.allocate(offer, NOON, [walt])
    assert Reservation.objects.get(member=walt).state == "held"  # the pool is off: no donation
    assert ledger.audit() == {}


def test_a_line_names_its_move_and_an_impossible_one_is_refused():
    assert ledger._pair("expired", None, None) == ("held", "pool")  # the usual move
    assert ledger._pair("expired", None, "donated") == ("held", "donated")
    assert ledger._pair("reserved", "donated", None) == ("donated", "held")
    assert ledger._pair("returned", "donated", None) == ("donated", "returned")
    with pytest.raises(ValueError):
        ledger._pair("claimed", "pool", None)
