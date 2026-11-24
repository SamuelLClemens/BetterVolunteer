"""Donating and the Community Pool under concurrent use (G6, PostgreSQL only: row locks): many members racing for one donated unit give it to exactly one, a unit tapped Claim and Donate at the same moment ends in one place only, and the ledger replays to the balances afterwards."""

import pytest

from apps.benefits import engine, ledger, pool
from apps.benefits.models import Reservation

from .conftest import NOON, donated_unit, released
from .test_concurrency import at_once, needs_postgres


@needs_postgres
@pytest.mark.django_db(transaction=True)
def test_many_members_racing_for_one_donated_unit_give_it_to_one(pool_on, make_offer, members):
    people = members(8)
    (donor,) = members(1)
    offer = released(make_offer(units=30))
    donated_unit(donor, offer)
    results = at_once(
        [(engine.reserve, (person, offer, NOON, None, "donated")) for person in people]
    )
    assert sorted(why for _hold, why in results) == [""] + ["none_left"] * 7
    offer.refresh_from_db()
    assert (offer.donated, offer.held) == (0, 1)
    assert Reservation.objects.filter(donor_unit__isnull=False).count() == 1
    assert ledger.audit() == {}


@needs_postgres
@pytest.mark.django_db(transaction=True)
def test_claim_and_donate_pressed_together_leave_the_unit_in_one_place(
    pool_on, make_offer, members
):
    (vera,) = members(1)
    offer = released(make_offer(units=30))
    hold, _why = engine.reserve(vera, offer, NOON)
    outcomes = at_once([(engine.claim, (vera, hold, NOON)), (pool.donate, (vera, hold, NOON))])
    assert sorted(done for done, _why in outcomes) == [False, True]
    offer.refresh_from_db()
    assert offer.claimed + offer.donated == 1 and offer.held == 0
    assert ledger.audit() == {}
