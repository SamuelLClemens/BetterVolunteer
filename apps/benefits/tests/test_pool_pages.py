"""The Community Pool's pages (G6): every page answers 404 while the pool switch is off; the sheet offers Donate and a donation shows to the donor as counts; a refused donation names the offer and says why; a nomination waits on the Rewards page and only its member answers it; and the partner's page is for owners and admins of a partner and answers every request alike."""

import pytest
from django.db.models import F
from django.urls import reverse

from apps.benefits import engine, pool, referral
from apps.benefits.models import Nomination, Offer

from .conftest import NOON, donated_unit, nominate, released

pytestmark = pytest.mark.django_db
WALL = "/en/rewards/offers/"
REWARDS = "/en/rewards/"
SENT = "Request sent. If a member uses that address"


def donate_url(offer):
    return reverse("benefits:donate", args=[offer.pk])


def stock(offer, free=3):
    Offer.objects.filter(pk=offer.pk).update(stock=F("units") - free, pool=free)
    offer.refresh_from_db()
    return offer


def page(response):
    return response.content.decode()


def test_with_the_pool_off_every_pool_page_is_a_404(
    client, engine_on, partner, org, owner, members, make_offer
):
    (vera,) = members(1)
    offer = stock(make_offer())
    client.force_login(vera)
    assert client.post(donate_url(offer)).status_code == 404
    assert client.post(reverse("benefits:nomination", args=[1])).status_code == 404
    assert f"/rewards/offers/{offer.pk}/donate/" not in page(client.get(WALL))
    assert "Donating a benefit does not work yet." in page(client.get(REWARDS))
    client.force_login(owner)
    assert client.get(reverse("benefits:referrals", args=[org.slug])).status_code == 404
    assert client.post(reverse("benefits:referral_end", args=[org.slug, 1])).status_code == 404


def test_the_sheet_offers_donate_and_a_donation_shows_to_the_donor_as_counts(
    client, pool_on, members, make_offer
):
    vera, walt = members(2)
    offer = stock(make_offer(title="Free coffee", per_member_limit=2))
    client.force_login(vera)
    assert f"/rewards/offers/{offer.pk}/donate/" in page(client.get(WALL))
    response = client.post(donate_url(offer))
    assert response.status_code == 302 and response.url == f"{REWARDS}#donate"
    text = page(client.get(REWARDS))
    assert "Donated: Free coffee at Corner Shop." in text
    assert "1 donated benefit is waiting in the Community Pool." in text
    assert pool.allocate_pool(offer, NOON, [walt]) == 1
    walt_hold = offer.reservations.get(member=walt)
    assert engine.claim(walt, walt_hold, NOON) == (True, "")
    text = page(client.get(REWARDS))
    assert "Your donation helped a member." in text and "waiting in the Community Pool" not in text


def test_a_refused_donation_names_the_offer_and_says_why(client, pool_on, members, make_offer):
    (idle,) = members(1, hours=0)
    offer = stock(make_offer(title="Free coffee"))
    client.force_login(idle)
    text = page(client.post(donate_url(offer), follow=True))
    assert "We could not donate Free coffee at Corner Shop." in text
    assert "Active members" in text and offer.reservations.count() == 0


def test_donate_needs_a_post_and_a_sign_in(client, pool_on, members, make_offer):
    offer = stock(make_offer())
    assert client.get(donate_url(offer)).status_code == 405
    response = client.post(donate_url(offer))
    assert response.status_code == 302 and "/login/" in response.url
    (vera,) = members(1)
    client.force_login(vera)
    assert client.post(reverse("benefits:donate", args=[offer.pk + 99])).status_code == 404


def test_a_nomination_waits_on_the_rewards_page_and_only_its_member_answers_it(
    client, pool_on, partner, org, owner, members
):
    vera, walt = members(2)
    referral.offer(owner, org, vera.email)
    row = Nomination.objects.get()
    url = reverse("benefits:nomination", args=[row.pk])
    client.force_login(vera)
    text = page(client.get(REWARDS))
    assert "City Shelter would like to nominate you" in text and "never a reason" in text
    client.force_login(walt)
    assert client.post(url, {"action": "accept"}).status_code == 404
    assert "would like to nominate you" not in page(client.get(REWARDS))
    client.force_login(vera)
    text = page(client.post(url, {"action": "accept"}, follow=True))
    assert "Accepted. You have first access to the Community Pool until" in text
    assert "Nominated by City Shelter" in text
    text = page(client.post(url, {"action": "stop"}, follow=True))
    assert "Stopped." in text and "Nominated by" not in text
    text = page(client.post(url, {"action": "accept"}, follow=True))
    assert "no longer waiting for an answer" in text


def test_the_partner_page_is_for_owners_and_admins_and_answers_every_address_alike(
    client, pool_on, partner, org, owner, coordinator, stranger, members
):
    (vera,) = members(1)
    url = reverse("benefits:referrals", args=[org.slug])
    client.force_login(stranger)
    assert client.get(url).status_code == 404  # not on this team
    client.force_login(coordinator)
    assert client.get(url).status_code == 302  # on the team, not an owner or admin
    client.force_login(owner)
    assert 'name="email"' in page(client.get(url))
    answers = [
        page(client.post(url, {"email": address}, follow=True))
        for address in (vera.email, "nobody@example.com")
    ]
    assert all(SENT in text for text in answers)
    assert Nomination.objects.count() == 1 and Nomination.objects.get().member == vera
    assert "1 request is waiting for an answer." in page(client.get(url))
    assert "Type the member" in page(client.post(url, {"email": "nope"}, follow=True))


def test_the_partner_page_lists_who_accepted_and_ends_a_nomination(
    client, pool_on, partner, org, owner, members, other_org
):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email)
    row = referral.respond(vera, Nomination.objects.get(), "accept")
    url = reverse("benefits:referrals", args=[org.slug])
    end = reverse("benefits:referral_end", args=[org.slug, row.pk])
    client.force_login(owner)
    text = page(client.get(url))
    assert "M1" in text and "First access until" in text and vera.email not in text
    stray = Nomination.objects.create(member=vera, partner=other_org, expires_at=row.expires_at)
    assert (
        client.post(reverse("benefits:referral_end", args=[org.slug, stray.pk])).status_code == 404
    )
    assert "Ended." in page(client.post(end, follow=True))
    row.refresh_from_db()
    assert row.state == "ended" and not referral.is_priority(vera)


def test_a_nonprofit_that_is_not_a_partner_has_no_page_and_no_link(
    client, pool_on, org, owner, partner
):
    link = "Nominate members for the Community Pool"
    volunteers = reverse("volunteers:list", args=[org.slug])
    client.force_login(owner)
    assert link in page(client.get(volunteers))
    partner.delete()
    assert link not in page(client.get(volunteers))
    assert client.get(reverse("benefits:referrals", args=[org.slug])).status_code == 404


def test_a_one_country_site_answers_404_for_the_other_countrys_offer_to_donate(
    client, pool_on, members, make_offer, settings
):
    (vera,) = members(1)
    offer = stock(make_offer())
    client.force_login(vera)
    settings.BV_COUNTRY = "IL"  # the Israeli site: this offer's business is American
    assert client.post(donate_url(offer)).status_code == 404
    settings.BV_COUNTRY = "US"
    assert client.post(donate_url(offer)).status_code == 302
    assert Offer.objects.get(pk=offer.pk).donated == 1


def test_an_offer_listed_only_for_its_donated_units_has_no_donate_button(
    client, pool_on, members, make_offer, org
):
    donor, picked = members(2)
    nominate(picked, org)
    offer = released(make_offer())
    donated_unit(donor, offer)  # the only free unit is now a donated one
    client.force_login(picked)
    sheet = page(client.get(WALL))
    assert f"/rewards/offers/{offer.pk}/claim/" in sheet  # first access: Claim is there
    assert f"/rewards/offers/{offer.pk}/donate/" not in sheet  # nothing free to donate from
