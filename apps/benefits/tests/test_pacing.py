"""Pacing (G5): an offer releases about its remaining units divided by its remaining days, once a day, so a budget does not vanish on day one; an offer of 10 units never releases an 11th (G4)."""

import math
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.benefits import engine, ledger
from apps.benefits.models import LedgerEntry

from .conftest import DAY0, days

pytestmark = pytest.mark.django_db


def ten_day_offer(make_offer, units):
    return make_offer(units=units, starts_at=DAY0, ends_at=DAY0 + timedelta(days=10))


def test_ten_units_over_ten_days_release_one_a_day(engine_on, make_offer):
    offer = ten_day_offer(make_offer, 10)
    assert [engine.release(offer, days(n)) for n in range(10)] == [1] * 10
    assert engine.release(offer, days(9, 20)) == 0


def test_each_day_releases_the_stock_divided_by_the_days_left(engine_on, make_offer):
    offer = ten_day_offer(make_offer, 25)
    shares = []
    for n in range(10):
        before, left = offer.stock, 10 - n
        shares.append(engine.release(offer, days(n)))
        offer.refresh_from_db()
        assert shares[-1] == math.ceil(before / left)  # near the budget per day
        assert abs(shares[-1] - before / left) < 1
    assert shares == [3, 3, 3, 3, 3, 2, 2, 2, 2, 2]
    assert (offer.stock, offer.pool) == (0, 25)


def test_days_the_job_missed_are_spread_over_the_days_left(engine_on, make_offer):
    offer = ten_day_offer(make_offer, 25)
    assert engine.release(offer, days(5)) == 5  # 25 units, 5 days left: not all at once


def test_one_release_a_day_however_often_the_job_runs(engine_on, make_offer):
    offer = ten_day_offer(make_offer, 10)
    assert engine.release(offer, days(0, 6)) == 1
    assert engine.release(offer, days(0, 23)) == 0
    with pytest.raises(IntegrityError), transaction.atomic():  # the database holds the line too
        ledger.move(offer, "released", 1, day=DAY0.date())
    assert LedgerEntry.objects.filter(offer=offer, kind="released").count() == 1


def test_an_offer_of_ten_units_never_releases_an_eleventh(engine_on, make_offer):
    offer = make_offer(units=10, starts_at=DAY0, ends_at=DAY0 + timedelta(days=3))
    for n in range(30):
        engine.release(offer, days(n))
    offer.refresh_from_db()
    released = sum(e.units for e in offer.ledger.filter(kind="released"))
    assert (released, offer.stock, offer.pool) == (10, 0, 10)
    with pytest.raises(ledger.Overdrawn):
        ledger.move(offer, "released", 1, day=days(40).date())
    offer.refresh_from_db()
    assert offer.pool == 10 and ledger.audit() == {}


def test_the_largest_offer_the_checks_allow_releases_whole(engine_on, make_offer):
    """99,999,999.99 a unit over 100 units is the most value the ledger's column holds: the release writes it."""
    one_day = {"ends_at": DAY0 + timedelta(days=1), "use_by": DAY0 + timedelta(days=1)}
    offer = make_offer(units=100, value_per_unit=Decimal("99999999.99"), **one_day)
    assert engine.release(offer, days(0)) == 100
    assert offer.ledger.get().value == Decimal("9999999999.00")


def test_nothing_is_released_before_the_start_after_the_end_or_while_off(
    switch, make_offer, engine_on
):
    offer = make_offer(starts_at=days(2, 0), ends_at=days(5, 0))
    assert engine.release(offer, days(1)) == 0
    assert engine.release(offer, days(5, 0)) == 0
    switch(enabled=False)
    assert engine.release(offer, days(3)) == 0
    assert not offer.ledger.exists()
