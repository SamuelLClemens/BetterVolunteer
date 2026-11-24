"""Claim through the wall (G4): an offer of 10 units never gives an 11th; a claim is one unit, shown under For you; a refusal is one plain sentence that names the offer; a draft offer is not found while a withdrawn offer's held unit stays claimable; Claim needs a POST and a sign-in; every reason the engine can give has a sentence; and a one-country site answers 404 for the other country's offer."""

from datetime import timedelta

import pytest
from django.db.models import F
from django.urls import reverse

from apps.benefits import engine, ledger, wall
from apps.benefits.models import Offer, Reservation

from .conftest import DAY0, days

WALL = "/en/rewards/offers/"
REWARDS = "/en/rewards/"
REASONS = (
    "off not_live not_active under_review level area own_business benefits_safe early_access "
    "offer_limit monthly_cap cash_cap none_left expired not_yours"
).split()


def claim_url(offer):
    return reverse("benefits:claim", args=[offer.pk])


def stock(offer, free=3):
    Offer.objects.filter(pk=offer.pk).update(stock=F("units") - free, pool=free)
    offer.refresh_from_db()
    return offer


def test_an_offer_of_ten_units_never_gives_an_eleventh_through_the_wall(
    client, engine_on, members, make_offer
):
    """G4: ten units are released once; eleven members press Claim; the eleventh is told none are left."""
    offer = make_offer(
        units=10, ends_at=DAY0 + timedelta(days=1)
    )  # today is its last day: one run releases all ten
    assert engine.release(offer) == 10
    assert engine.release(offer) == 0  # a second run, or a day with no stock, releases nothing more
    people = members(11)
    results = []
    for member in people:
        client.force_login(member)
        response = client.post(claim_url(offer), follow=True)
        results.append("Every unit of this offer has been claimed." in response.content.decode())
    offer.refresh_from_db()
    assert results == [False] * 10 + [True]
    assert (offer.claimed, offer.pool, offer.stock) == (10, 0, 0)
    assert Reservation.objects.filter(offer=offer).count() == 10
    assert ledger.audit() == {}  # the lines replay to the balances


def test_a_claim_is_one_unit_shown_under_for_you(client, engine_on, members, make_offer):
    (member,) = members(1)
    offer = stock(make_offer(title="Free coffee"))
    client.force_login(member)
    response = client.post(claim_url(offer))
    assert response.status_code == 302 and response.url == f"{REWARDS}#for-you"
    page = client.get(REWARDS).content.decode()
    assert "Claimed: Free coffee at Corner Shop. Show it at the counter by" in page
    section = page.split('id="for-you"', 1)[1].split("</section>")[0]
    assert "Ready to use" in section and "Free coffee" in section and "Corner Shop" in section
    assert "Show this at the counter by" in section
    assert Offer.objects.get(pk=offer.pk).claimed == 1


def test_a_refusal_is_one_plain_sentence_that_names_the_offer(
    client, engine_on, members, make_offer
):
    (member,) = members(1)  # level 1: one claim a month
    first, second = stock(make_offer(title="Free coffee")), stock(make_offer(title="Free roll"))
    client.force_login(member)
    assert client.post(claim_url(first)).status_code == 302
    response = client.post(claim_url(second), follow=True)
    page = response.content.decode()
    assert response.redirect_chain[-1][0] == WALL
    assert "We could not claim Free roll at Corner Shop." in page
    assert "You have claimed as many offers as your level allows this month." in page
    assert Offer.objects.get(pk=second.pk).claimed == 0


def test_the_last_unit_taken_by_someone_else_is_told_plainly(
    client, engine_on, members, make_offer
):
    quick, slow = members(2)
    offer = stock(make_offer(title="Free coffee"), free=1)
    assert engine.claim_offer(quick, offer)[0] is not None
    client.force_login(slow)
    page = client.post(claim_url(offer), follow=True).content.decode()
    assert (
        "We could not claim Free coffee at Corner Shop. Every unit of this offer has been claimed."
        in page
    )


def test_a_held_unit_is_claimed_not_a_second_one(client, engine_on, members, make_offer):
    (member,) = members(1, hours=60)
    offer = stock(make_offer(per_member_limit=2))
    unit, _why = engine.reserve(member, offer)
    client.force_login(member)
    client.post(claim_url(offer))
    unit.refresh_from_db()
    assert unit.state == "claimed"
    assert Reservation.objects.filter(offer=offer).count() == 1


def test_a_draft_offer_is_not_found_but_a_withdrawn_offers_held_unit_stays_claimable(
    client, engine_on, members, make_offer, shop_owner
):
    (member,) = members(1)
    draft = make_offer(state="draft")
    client.force_login(member)
    assert client.post(claim_url(draft)).status_code == 404
    offer = stock(make_offer(title="Pulled offer"))
    unit, _why = engine.reserve(member, offer)
    from apps.benefits import inventory

    inventory.withdraw(shop_owner, offer)
    assert client.post(claim_url(offer)).status_code == 302
    unit.refresh_from_db()
    assert unit.state == "claimed"  # units already held stay valid


def test_claim_needs_a_post_a_sign_in_and_the_switch(client, members, make_offer, engine_on):
    (member,) = members(1)
    offer = stock(make_offer())
    assert client.post(claim_url(offer)).status_code == 302  # a visitor goes to log in
    client.force_login(member)
    assert client.get(claim_url(offer)).status_code == 405


def test_claim_answers_404_while_the_engine_is_off(client, members, make_offer, engine_on, switch):
    (member,) = members(1)
    offer = stock(make_offer())
    switch(enabled=False)
    assert client.post(claim_url(offer)).status_code == 404  # a visitor too
    client.force_login(member)
    assert client.post(claim_url(offer)).status_code == 404
    assert Reservation.objects.count() == 0


@pytest.mark.parametrize("reason", REASONS)
def test_every_reason_the_engine_can_give_has_its_own_sentence(reason, make_offer):
    offer = make_offer(min_level=3)
    said = wall.sentence(reason, offer)
    assert said != wall.sentence("no-such-reason", offer)  # not the general sentence
    assert said[0].isupper() and said.endswith(".") and "_" not in said  # a sentence, never a code


def test_an_unknown_reason_still_reads_as_a_sentence(make_offer):
    assert (
        wall.sentence("brand_new", make_offer())
        == "Something stopped this claim. Nothing was claimed."
    )


def test_a_one_country_site_answers_404_for_the_other_countrys_offer(
    client, engine_on, members, make_offer, settings
):
    (member,) = members(1)
    offer = stock(make_offer())
    client.force_login(member)
    settings.BV_COUNTRY = "IL"  # the Israeli site: this offer's business is American
    assert client.post(claim_url(offer)).status_code == 404
    settings.BV_COUNTRY = "US"
    assert client.post(claim_url(offer)).status_code == 302
    assert Offer.objects.get(pk=offer.pk).claimed == 1


def test_the_offer_that_has_not_started_is_refused_with_its_reason(
    client, engine_on, members, make_offer
):
    (member,) = members(1)
    offer = stock(make_offer(starts_at=days(7), ends_at=days(14)))
    client.force_login(member)
    page = client.post(claim_url(offer), follow=True).content.decode()
    assert "This offer has ended, or has not started yet." in page
    assert DAY0 and Reservation.objects.count() == 0
