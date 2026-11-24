"""For you on the Rewards page (G4): nothing is drawn while the engine is off and nothing is claimed; units held for the member come with Claim and the time; claimed units show to be used at the counter, even while the engine is off; and the section counts the offers that are open, or says the member is all caught up. Donate my benefits stays first."""

from django.db.models import F
from django.urls import reverse

from apps.benefits import engine
from apps.benefits.models import Offer

REWARDS = "/en/rewards/"


def stock(offer, free=3):
    Offer.objects.filter(pk=offer.pk).update(stock=F("units") - free, pool=free)
    offer.refresh_from_db()
    return offer


def section(html):
    return html.split('id="for-you"', 1)[1].split("</section>")[0] if 'id="for-you"' in html else ""


def test_for_you_is_not_drawn_while_the_engine_is_off(client, members):
    (member,) = members(1)
    client.force_login(member)
    html = client.get(REWARDS).content.decode()
    assert 'id="for-you"' not in html
    assert html.index('id="donate-title"') < html.index('id="summary-title"')


def test_a_member_with_nothing_is_all_caught_up(client, engine_on, members):
    (member,) = members(1)
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "You are all caught up" in text and "open to you" not in text


def test_a_held_unit_comes_with_claim_and_the_time(client, engine_on, members, make_offer):
    (member,) = members(1)
    offer = stock(make_offer(title="Free coffee"))
    unit, why = engine.reserve(member, offer)
    assert why == ""
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "Held for you" in text and "Free coffee" in text and "Corner Shop" in text
    assert "Held for you until" in text
    assert f'action="{reverse("benefits:claim", args=[offer.pk])}"' in text
    assert "caught up" not in text and unit.pk


def test_open_offers_are_counted_with_a_link_to_the_wall(client, engine_on, members, make_offer):
    (member,) = members(1)
    stock(make_offer(title="Free coffee"))
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "1 offer is open to you" in text and 'href="/en/rewards/offers/"' in text
    stock(make_offer(title="Free roll"))
    text = section(client.get(REWARDS).content.decode())
    assert "2 offers are open to you" in text


def test_claimed_units_stay_visible_while_the_engine_is_off(
    client, engine_on, members, make_offer, switch
):
    """Nothing a member claimed is lost when the switch goes back off: the unit still shows, and no offer or hold does."""
    (member,) = members(1, hours=60)
    offer = stock(make_offer(title="Free coffee", per_member_limit=2))
    held = stock(make_offer(title="Free roll"))
    engine.claim_offer(member, offer)
    engine.reserve(member, held)
    switch(enabled=False)
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "Ready to use" in text and "Free coffee" in text
    assert "Held for you" not in text and "open to you" not in text and "caught up" not in text
    assert client.get("/en/rewards/offers/").status_code == 404


def test_a_voucher_shows_its_terms_and_the_use_by_day(client, engine_on, members, make_offer):
    (member,) = members(1)
    offer = stock(make_offer(title="Free coffee", terms="One per visit. Made-up terms."))
    engine.claim_offer(member, offer)
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "Show this at the counter by" in text and "One per visit. Made-up terms." in text
    assert "<summary>Terms</summary>" in text


def test_the_donate_card_says_offers_are_open_only_while_they_are(
    client, engine_on, members, switch
):
    """The card used to say nothing can be claimed; once offers exist that would be false."""
    (member,) = members(1)
    client.force_login(member)
    on = client.get(REWARDS).content.decode()
    assert "Offers are open: see For you below." in on
    assert "Businesses have not listed any benefits yet" not in on
    switch(enabled=False)
    off = client.get(REWARDS).content.decode()
    assert "Businesses have not listed any benefits yet" in off and "Offers are open" not in off


def test_a_member_who_is_not_active_is_told_why_not_that_they_are_caught_up(
    client, engine_on, members
):
    (member,) = members(1, hours=0)
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "Offers are for Active members: 8 verified volunteer hours in the last 365 days." in text
    assert "Find a volunteer day" in text and "caught up" not in text


def test_a_member_who_used_the_months_claims_is_told_so(
    client, engine_on, members, make_offer, shop_owner
):
    (member,) = members(1)  # level 1: one claim a month
    unit, _why = engine.claim_offer(member, stock(make_offer()))
    engine.redeem(shop_owner, unit)  # the cashier recorded the use: nothing is left to show
    client.force_login(member)
    text = section(client.get(REWARDS).content.decode())
    assert "You have claimed as many offers as your level allows this month." in text
    assert "caught up" not in text and "Ready to use" not in text
