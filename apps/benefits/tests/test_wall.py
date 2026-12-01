"""The offers wall (G4): it answers 404 while the engine is off and sends a visitor to log in; an offer outside its dates never shows; each business shows as a chip with its name until BZ1 adds logos; the sheet carries the terms and Claim; held units come first; the other country's offers never show; and an empty wall says why."""

import re
from datetime import timedelta

from django.db import connection
from django.db.models import F
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.benefits import engine, wall
from apps.benefits.models import Offer
from apps.orgs import services as orgs
from apps.sponsors.tests.conftest import BUSINESS

from .conftest import DAY0, days

WALL = "/en/rewards/offers/"


def stock(offer, free=3):
    """Put `free` units of the offer in its pool without the daily run (the balances still add up)."""
    Offer.objects.filter(pk=offer.pk).update(stock=F("units") - free, pool=free)
    offer.refresh_from_db()
    return offer


def chips(html):
    return html.count('class="logo-chip"')


def chip_buttons(html):
    """The chips as drawn: each is one button."""
    return re.findall(r'<button class="logo-chip".*?</button>', html, re.S)


def test_the_wall_answers_404_while_the_engine_is_off(client, members):
    (member,) = members(1)
    assert client.get(WALL).status_code == 404  # a visitor too: the page does not exist
    client.force_login(member)
    assert client.get(WALL).status_code == 404


def test_a_visitor_is_sent_to_log_in_and_back(client, engine_on):
    response = client.get(WALL)
    assert response.status_code == 302
    assert response.url == "/en/login/?next=/en/rewards/offers/"


def test_an_offer_outside_its_dates_never_shows(client, engine_on, members, make_offer):
    """G4: an offer that has not started, or has ended, is not on the wall even with units free in its pool."""
    (member,) = members(1)
    live = stock(make_offer(title="Open now"))
    soon = stock(make_offer(title="Starts next week", starts_at=days(7), ends_at=days(14)))
    old = make_offer(title="Ended last week")
    Offer.objects.filter(pk=old.pk).update(starts_at=DAY0 - timedelta(days=14), ends_at=days(-1))
    stock(old)
    assert (live.pool, soon.pool, old.pool) == (3, 3, 3)
    client.force_login(member)
    html = client.get(WALL).content.decode()
    assert "Open now" in html
    assert "Starts next week" not in html and "Ended last week" not in html
    assert chips(html) == 1


def test_each_business_shows_as_a_chip_with_its_name_not_a_logo(
    client, engine_on, members, make_offer, second_shop
):
    """Businesses have no logo field until BZ1: the chip is the first letter and the name."""
    (member,) = members(1)
    stock(make_offer(title="Free coffee"))
    stock(make_offer(title="Free roll", business=second_shop))  # Bea owns both shops
    client.force_login(member)
    html = client.get(WALL).content.decode()
    assert chips(html) == 2
    assert (
        "<strong><bdi>Corner Shop</bdi></strong>" in html
        and "<strong><bdi>Corner Bakery</bdi></strong>" in html
    )
    assert html.count('<span class="logo"><span aria-hidden="true">C</span></span>') == 2
    assert not any("<img" in chip for chip in chip_buttons(html))


def test_a_logo_shows_when_the_business_has_one(
    client, engine_on, members, make_offer, monkeypatch
):
    (member,) = members(1)
    stock(make_offer())
    monkeypatch.setattr(wall, "logo_url", lambda business: "/static/made-up-logo.png")
    client.force_login(member)
    html = client.get(WALL).content.decode()
    (chip,) = chip_buttons(html)
    assert '<img src="/static/made-up-logo.png" alt=""' in chip
    assert 'aria-hidden="true">C</span>' not in chip and "Corner Shop" in chip


def test_the_sheet_has_the_issuer_kind_value_terms_use_by_and_claim(
    client, engine_on, members, make_offer
):
    (member,) = members(1)
    offer = stock(make_offer(terms="Dine in only. <b>Made-up</b> terms.", kind="gift_card"))
    client.force_login(member)
    html = client.get(WALL).content.decode()
    sheet = html.split(f'id="sheet-o{offer.pk}"', 1)[1].split("</li>")[0]
    assert "popover" in html and f'popovertarget="sheet-o{offer.pk}"' in html
    assert "Corner Shop" in sheet and "Gift card" in sheet and "$5" in sheet
    assert (
        "Dine in only. &lt;b&gt;Made-up&lt;/b&gt; terms." in sheet
    )  # shown as written, never as markup
    assert "Use by" in sheet and "Claim" in sheet
    assert f'action="{reverse("benefits:claim", args=[offer.pk])}"' in sheet
    assert "Donate" not in sheet  # Donate waits for G6


def test_held_units_come_first_and_are_not_listed_twice(client, engine_on, members, make_offer):
    (member,) = members(1, hours=60)  # level 4: two claims a month, so a held unit leaves room
    kept = stock(make_offer(title="Held coffee"))
    other = stock(make_offer(title="Other roll"))
    unit, why = engine.reserve(member, kept)
    assert why == "" and unit is not None
    client.force_login(member)
    html = client.get(WALL).content.decode()
    assert html.index("Held for you") < html.index("More offers for you")
    assert "Held until" in html and "Held for you until" in html
    assert html.count("Held coffee") == 2  # its chip and its sheet, once each
    assert f'id="sheet-h{unit.pk}"' in html and f'id="sheet-o{kept.pk}"' not in html
    assert f'id="sheet-o{other.pk}"' in html


def test_the_other_countrys_offers_never_show(
    client, engine_on, members, make_offer, shop_owner, staff_member
):
    """M1: a country version lists only its own country's offers."""
    israeli = orgs.register(
        shop_owner, {**BUSINESS, "name": "קפה אביב", "country": "IL", "city": "Tel Aviv"}
    )
    orgs.review(israeli, "approved", None)
    stock(make_offer(title="US coffee"))
    stock(make_offer(title="IL coffee", business=israeli))
    (us_member,) = members(1)
    (il_member,) = members(1, city="Tel Aviv", country="IL", name="il")
    client.force_login(us_member)
    assert "US coffee" in client.get(WALL).content.decode()
    assert "IL coffee" not in client.get(WALL).content.decode()
    client.force_login(il_member)
    client.cookies["bv_market"] = "IL"
    html = client.get(WALL).content.decode()
    assert "IL coffee" in html and "US coffee" not in html


def test_an_empty_wall_says_why(client, engine_on, members, make_offer):
    inactive, capable = members(1, hours=0)[0], members(1)[0]
    client.force_login(inactive)
    assert "Offers open when you are Active" in client.get(WALL).content.decode()
    client.force_login(capable)
    assert "No offer fits you right now" in client.get(WALL).content.decode()
    offer = stock(make_offer())
    unit, _why = engine.claim_offer(capable, offer)
    assert unit is not None  # level 1: one claim a month, and it is used
    html = client.get(WALL).content.decode()
    assert "You have used this month" in html and chips(html) == 0


def test_the_wall_costs_at_most_one_query_for_each_offer_the_gate_reads(
    client, engine_on, members, make_offer
):
    (member,) = members(1)
    client.force_login(member)
    for number in range(2):
        stock(make_offer(title=f"Offer {number}"))
    client.get(WALL)  # the first request reads what later ones keep
    with CaptureQueriesContext(connection) as few:
        client.get(WALL)
    for number in range(2, 12):
        stock(make_offer(title=f"Offer {number}"))
    with CaptureQueriesContext(connection) as many:
        html = client.get(WALL).content.decode()
    assert chips(html) == 12
    # The page adds none; the gate's own team check (`gate.on_team`) is one query for each live offer (NOTES, Carried).
    assert len(many) - len(few) <= 10
