"""First access to the Community Pool (G6): a member a partner nominated, and who accepted, is held a donated unit before a better-ranked member and may claim one from the wall; the others follow in the normal order; the gate still applies to everyone; and nothing changes while the pool switch is off or the nomination has ended."""

from datetime import timedelta

import pytest

from apps.benefits import engine, gate, ledger, pool, referral
from apps.benefits.models import Reservation
from apps.levels.tests.conftest import give_hours

from .conftest import NOON, donated_unit, nominate, released

pytestmark = pytest.mark.django_db


def key(user, offer):
    return gate.member_key(gate.standing(user, NOON), gate.counts(user, NOON), offer)


def test_a_nominated_member_is_held_the_unit_before_a_better_ranked_member(
    pool_on, make_offer, members, org
):
    donor, plain, picked = members(3)
    give_hours(plain, org, 70, first_day=12)  # the most recent minutes: first in the normal order
    nominate(picked, org)
    offer = released(make_offer(units=30))
    donated_unit(donor, offer)
    assert key(plain, offer) < key(picked, offer)  # so the test can tell the two orders apart
    assert pool.allocate_pool(offer, NOON, [plain, picked]) == 1
    assert Reservation.objects.get(offer=offer, member__in=[plain, picked]).member == picked
    assert ledger.audit() == {}


def test_the_others_follow_in_the_normal_order_when_there_is_more_than_one_unit(
    pool_on, make_offer, members, org
):
    donor, plain, picked = members(3)
    give_hours(plain, org, 70, first_day=12)
    nominate(picked, org)
    offer = released(make_offer(units=30, per_member_limit=2))
    donated_unit(donor, offer)
    donated_unit(members(1, hours=60)[0], offer)
    assert pool.allocate_pool(offer, NOON, [plain, picked]) == 2
    assert sorted(
        offer.reservations.filter(state="held").values_list("member", flat=True)
    ) == sorted([plain.pk, picked.pk])
    assert ledger.audit() == {}


def test_a_nominated_member_claims_a_donated_unit_first_and_others_never_do(
    pool_on, make_offer, members, org
):
    donor, plain, picked = members(3)
    nominate(picked, org)
    offer = released(make_offer(units=30))  # three free units and then one donated unit
    donated_unit(donor, offer)
    assert engine.claim_offer(plain, offer, NOON)[1] == ""  # a plain claim takes a free unit
    offer.refresh_from_db()
    assert (offer.pool, offer.donated) == (1, 1)
    hold, why = engine.claim_offer(picked, offer, NOON)
    offer.refresh_from_db()
    assert why == "" and hold.donor_unit is not None
    assert (offer.pool, offer.donated) == (1, 0)  # the donated unit, not a free one
    assert ledger.audit() == {}


def test_an_offer_with_only_donated_units_is_listed_for_the_nominated_member_alone(
    pool_on, make_offer, members, org
):
    donor, plain, picked = members(3)
    nominate(picked, org)
    offer = released(make_offer())
    donated_unit(donor, offer)  # the only free unit is now a donated one
    assert gate.offers_for(picked, "US", NOON) == [offer]
    assert gate.offers_for(plain, "US", NOON) == []
    assert engine.claim_offer(plain, offer, NOON) == (None, "none_left")


def test_the_gate_still_applies_to_a_nominated_member(pool_on, make_offer, members, org):
    donor, idle, active = members(1)[0], members(1, hours=0)[0], members(1)[0]
    nominate(idle, org)
    nominate(active, org)
    offer = released(make_offer(units=30))
    donated_unit(donor, offer)
    assert engine.claim_offer(idle, offer, NOON) == (None, "not_active")
    assert pool.allocate_pool(offer, NOON, [idle, active]) == 1
    assert Reservation.objects.filter(offer=offer, member=active, state="held").count() == 1


def test_a_nomination_that_ended_or_a_switch_that_is_off_gives_no_first_access(
    pool_on, switch, make_offer, members, org
):
    donor, picked = members(2)
    row = nominate(picked, org)
    offer = released(make_offer())
    donated_unit(donor, offer)
    assert gate.offers_for(picked, "US", NOON) == [offer]
    row.expires_at = NOON - timedelta(seconds=1)
    row.save()
    assert gate.offers_for(picked, "US", NOON) == [] and not referral.is_priority(picked, NOON)
    row.expires_at = NOON + timedelta(days=5)
    row.save()
    switch(enabled=True, pool_enabled=False)
    assert gate.offers_for(picked, "US", NOON) == []
    assert pool.allocate_pool(offer, NOON, [picked]) == 0
    assert engine.claim_offer(picked, offer, NOON) == (None, "none_left")
