"""No over-allocation under concurrent claims (G5): many members claiming the last units at the same moment, one member racing themself, and one member racing across two offers never get more than there is (row locks, on PostgreSQL); on every database the balance checks refuse a pool below zero even when a caller skipped the lock."""

import threading
from datetime import timedelta

import pytest
from django.db import IntegrityError, connection, transaction
from django.db.models import F

from apps.benefits import engine, ledger
from apps.benefits.models import Offer, Reservation

from .conftest import DAY0, NOON

needs_postgres = pytest.mark.skipif(
    connection.vendor != "postgresql", reason="row locks need PostgreSQL (CI and production)"
)


def at_once(calls):
    """Run each (function, args) in its own thread and database connection, released together; returns their results."""
    gate, results, lock = threading.Barrier(len(calls)), [], threading.Lock()

    def run(function, args):
        try:
            gate.wait(timeout=30)
            outcome = function(*args)
            with lock:
                results.append(outcome)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=call) for call in calls]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert len(results) == len(calls), "a claim did not finish"
    return results


def last_day_offer(make_offer, units, **fields):
    """An offer ending tonight: today's release puts every unit in the pool."""
    offer = make_offer(units=units, ends_at=DAY0 + timedelta(days=1), **fields)
    engine.release(offer, NOON)
    offer.refresh_from_db()
    return offer


@needs_postgres
@pytest.mark.django_db(transaction=True)
def test_no_over_allocation_under_concurrent_claims(engine_on, make_offer, members):
    people = members(12)
    offer = last_day_offer(make_offer, 3)
    reasons = [
        why for _hold, why in at_once([(engine.claim_offer, (p, offer, NOON)) for p in people])
    ]
    assert sorted(reasons) == [""] * 3 + ["none_left"] * 9
    offer.refresh_from_db()
    assert (offer.pool, offer.claimed) == (0, 3)
    assert Reservation.objects.filter(offer=offer).count() == 3
    assert ledger.audit() == {}


@needs_postgres
@pytest.mark.django_db(transaction=True)
def test_one_member_racing_themself_gets_one_unit(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = last_day_offer(make_offer, 8)
    reasons = [why for _hold, why in at_once([(engine.claim_offer, (vera, offer, NOON))] * 8)]
    assert reasons.count("") == 1 and reasons.count("offer_limit") == 7
    assert ledger.audit() == {}


@needs_postgres
@pytest.mark.django_db(transaction=True)
def test_one_member_racing_across_offers_keeps_the_monthly_cap(engine_on, make_offer, members):
    (vera,) = members(1)  # level 1: one claim a month
    coffee = last_day_offer(make_offer, 4, title="Coffee")
    bread = last_day_offer(make_offer, 4, title="Bread")
    calls = [(engine.claim_offer, (vera, coffee, NOON)), (engine.claim_offer, (vera, bread, NOON))]
    reasons = [why for _hold, why in at_once(calls * 3)]
    assert reasons.count("") == 1  # the winner's own offer says offer_limit, the other monthly_cap
    assert sorted(set(reasons) - {""}) == ["monthly_cap", "offer_limit"]
    assert reasons.count("monthly_cap") == 3 and reasons.count("offer_limit") == 2
    assert Reservation.objects.filter(member=vera).count() == 1
    assert ledger.audit() == {}


@pytest.mark.django_db
def test_the_database_refuses_a_pool_below_zero_or_units_that_do_not_add_up(make_offer):
    offer = make_offer()  # nothing released: the pool is empty
    with pytest.raises(IntegrityError), transaction.atomic():
        Offer.objects.filter(pk=offer.pk).update(pool=F("pool") - 1, held=F("held") + 1)
    with pytest.raises(IntegrityError), transaction.atomic():
        Offer.objects.filter(pk=offer.pk).update(pool=F("pool") + 1)  # a unit from nowhere


@pytest.mark.django_db
def test_a_caller_that_skipped_the_lock_still_cannot_give_a_unit_twice(
    engine_on, make_offer, members, monkeypatch
):
    vera, walt = members(2)
    offer = last_day_offer(make_offer, 1)
    stale = Offer.objects.select_related("business").get(pk=offer.pk)  # read before Vera's hold
    assert engine.reserve(vera, offer, NOON)[1] == ""
    monkeypatch.setattr(engine, "_locked", lambda pk: stale)  # as if the lock were forgotten
    assert engine.reserve(walt, offer, NOON) == (None, "none_left")
    assert Reservation.objects.filter(offer=offer).count() == 1
    assert ledger.audit() == {}
