"""Growth numbers (BZ3): new and returning volunteer-customers, the repeat rate, visits and cost, and the ledger's lines, each counted from stored rows for one business and one window."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.benefits import engine, ledger
from apps.benefits.models import LedgerEntry
from apps.benefits.tests.conftest import NOON, days, released

from .. import growth
from .helpers import people, scan, use_unit

pytestmark = pytest.mark.django_db
NOW = timezone.now()
LONG_AGO = NOW - timedelta(days=200)
LATELY = NOW - timedelta(days=5)


def numbers(business, days=90):
    return growth.collect(business, days, now=NOW)


def test_new_and_returning_are_split_by_the_first_use(pledged, django_user_model):
    fresh, loyal, old = (
        people(django_user_model, n, name) for n, name in ((12, "fresh"), (11, "loyal"), (3, "old"))
    )
    for token, member in enumerate(fresh, 1):
        scan(pledged, member, LATELY, token)  # first use in the window
    for token, member in enumerate(loyal, 1):
        scan(pledged, member, LONG_AGO, token)  # first use before it
        scan(pledged, member, LATELY, token + 100)  # and again in it
    for token, member in enumerate(old, 1):
        scan(pledged, member, LONG_AGO, token)  # only before the window
    got = numbers(pledged)
    assert (got.new, got.returning, got.people) == (12, 11, 23)
    assert got.visits == 12 + 11  # the three who came only long ago are not visits of the window


def test_a_member_who_scanned_and_used_a_unit_is_one_person(
    pledged, shop_owner, make_offer, django_user_model
):
    [sam] = people(django_user_model, 1, "sam")
    offer = make_offer()
    scan(pledged, sam, LONG_AGO)  # first use: a scan, long ago
    use_unit(offer, sam, LATELY, actor=shop_owner)  # now a used unit
    got = numbers(pledged)
    assert (got.new, got.returning, got.people, got.visits) == (0, 1, 1, 1)
    assert got.repeat == 1  # two uses in all, one of them in the window


def test_the_repeat_rate_counts_members_with_two_uses_ever(pledged, django_user_model):
    once, twice = people(django_user_model, 10, "once"), people(django_user_model, 12, "twice")
    for token, member in enumerate(once, 1):
        scan(pledged, member, LATELY, token)
    for token, member in enumerate(twice, 1):
        scan(pledged, member, LATELY, token)
        scan(pledged, member, LATELY - timedelta(days=1), token + 100)
    got = numbers(pledged)
    assert (got.people, got.repeat) == (22, 12)


def test_a_deleted_account_adds_visits_but_never_a_person(pledged, django_user_model):
    members = people(django_user_model, 10, "kept")
    for token, member in enumerate(members, 1):
        scan(pledged, member, LATELY, token)
    scan(pledged, None, LATELY, 900)
    scan(pledged, None, LATELY, 901)
    got = numbers(pledged)
    assert (got.people, got.visits, got.new) == (10, 12, 10)


def test_cost_adds_the_discount_on_typed_totals_and_the_value_of_used_units(
    pledged, shop_owner, make_offer, django_user_model
):
    ten = people(django_user_model, 10, "buyer")
    offer = make_offer(value_per_unit=Decimal("4.50"))
    for token, member in enumerate(ten, 1):
        scan(pledged, member, LATELY, token, cents=2000)  # a 10% discount on 20.00 is 2.00
    scan(pledged, ten[0], LATELY, 500)  # no total typed: a visit, but no known cost
    for member in ten[:2]:
        use_unit(offer, member, LATELY, actor=shop_owner)
    got = numbers(pledged)
    assert got.currency == "USD"
    assert got.cost == Decimal("29.00")  # 10 scans at 2.00 and 2 units at 4.50
    assert (got.costed_visits, got.costed_people, got.visits) == (12, 10, 13)


def test_another_business_never_counts(pledged, make_business, django_user_model):
    elsewhere = make_business("Other Shop")
    for token, member in enumerate(people(django_user_model, 14, "far"), 1):
        scan(elsewhere, member, LATELY, token)
    got = numbers(pledged)
    assert (got.people, got.visits, got.reached) == (0, 0, 0)
    assert all(count == 0 for count in got.units.values())


def test_the_window_decides_what_is_new(pledged, django_user_model):
    [early] = people(django_user_model, 1, "early")
    scan(pledged, early, NOW - timedelta(days=40))
    assert numbers(pledged, days=30).people == 0  # not inside 30 days
    wide = numbers(pledged, days=60)
    assert (wide.new, wide.returning) == (1, 0)  # inside 60 days, and it is the first use


def test_the_ledger_numbers_match_the_ledger_lines(
    pledged, shop_owner, make_offer, members, engine_on
):
    offer = make_offer(units=300, starts_at=days(-4), ends_at=days(10), use_by=days(20))
    released(offer, NOON)
    crowd = members(12)
    for member in crowd:
        hold, why = engine.reserve(member, offer, NOON)
        assert hold is not None, why
        assert engine.claim(member, hold, NOON) == (True, "")
    for hold in offer.reservations.all()[:11]:
        assert engine.redeem(shop_owner, hold, NOON) == (True, "")
    assert ledger.disagreements(offer) == []
    got = growth.collect(pledged, 90, now=NOON + timedelta(hours=1))
    for kind in ("released", "reserved", "claimed", "redeemed"):
        total = sum(
            LedgerEntry.objects.filter(offer=offer, kind=kind).values_list("units", flat=True)
        )
        assert got.units[kind] == total, kind
    assert (got.members["reserved"], got.members["claimed"], got.members["redeemed"]) == (
        12,
        12,
        11,
    )
    assert got.reached == 12
    assert got.cost == Decimal("55.00")  # 11 units used at 5.00
    assert got.new == 11  # the eleven who used their unit are new volunteer-customers


def test_units_that_came_back_count_only_when_a_member_had_them(pledged, make_offer):
    offer = make_offer()
    for source in ("stock", "pool", "claimed", "donated"):
        LedgerEntry.objects.create(
            offer=offer,
            kind="returned",
            source=source,
            target="returned",
            units=2,
            value=Decimal("10"),
            currency=offer.currency,
            at=LATELY,
        )
    got = numbers(pledged)
    assert got.units["returned"] == 4  # the two lines from claimed and donated, 2 units each
