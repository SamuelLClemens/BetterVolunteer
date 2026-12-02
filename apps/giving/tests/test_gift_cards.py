"""A gift card amount (BZ6): the site works out the cards, approval makes one paced offer of kind gift_card, nothing reaches a member while the cap is null, the order has no hours in it, no early window, no minor, benefits-safe mode hides it, and the pledge's amounts lock once an offer exists. Nothing here stores a card code."""

import json
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.benefits import engine, gate
from apps.benefits.models import Offer, Reservation
from apps.giving import config, gift, grant, services
from apps.giving.models import GivingPledge
from apps.sandbox import overrides

pytestmark = pytest.mark.django_db

CARD = {"kind": "gift_card", "units": None, "face_value_minor": 2500, "total_minor": 900_000}


@pytest.fixture
def gifts_on(giving_on, engine_on):
    giving_on(grants_enabled=True, gift_amounts_enabled=True)


def approved(make_pledge, staff_member, **fields):
    return make_pledge("approved", staff=staff_member, **{**CARD, **fields})


def test_the_cards_are_worked_out_never_typed(gifts_on, make_pledge):
    pledge = make_pledge(**{**CARD, "total_minor": 200_000, "units": 7})
    assert pledge.units == 80  # $2,000 in cards of $25
    view = gift.team_view(pledge)
    assert view["cards"] == 80 and view["remainder"] == ""
    odd = make_pledge(**{**CARD, "total_minor": 201_000})
    assert gift.team_view(odd)["cards"] == 80 and gift.team_view(odd)["remainder"] == "$10"


def test_approval_makes_one_paced_gift_card_offer(gifts_on, make_pledge, staff_member):
    offer = approved(make_pledge, staff_member).offer
    assert offer.kind == "gift_card" and offer.claim_mode == "paced" and offer.state == "approved"
    assert offer.units == 360 and offer.value_per_unit == Decimal("25")
    assert offer.per_member_limit == 1 and offer.currency == "USD"
    assert Offer.objects.count() == 1


def test_no_offer_while_the_gift_switch_is_off(giving_on, engine_on, make_pledge, staff_member):
    giving_on(grants_enabled=True)  # BZ5 on, BZ6 off
    pledge = approved(make_pledge, staff_member)
    assert pledge.offer_id is None and Offer.objects.count() == 0


def test_nothing_reaches_a_member_while_the_cap_is_null(
    giving_on, switch, make_pledge, staff_member, members
):
    giving_on(grants_enabled=True, gift_amounts_enabled=True)
    switch(enabled=True)  # the file's own cap: null in each currency
    offer = approved(make_pledge, staff_member).offer
    members(3)
    engine.release(offer, timezone.now())
    engine.allocate(offer, timezone.now())
    assert Reservation.objects.count() == 0


def test_with_a_cap_the_engine_holds_cards_in_the_fixed_order(
    gifts_on, make_pledge, staff_member, members
):
    offer = approved(make_pledge, staff_member).offer
    members(3)
    engine.release(offer, timezone.now())
    engine.allocate(offer, timezone.now())
    held = Reservation.objects.filter(offer=offer)
    assert held.exists() and held.values("member").distinct().count() == held.count()


def test_the_order_has_no_hours_and_the_earlier_account_wins(
    gifts_on, make_pledge, staff_member, members
):
    offer = approved(make_pledge, staff_member).offer
    early, late = members(1, hours=8, name="a") + members(1, hours=40, name="b")
    now = timezone.now()
    keys = {
        u: gate.member_key(gate.standing(u, now), gate.counts(u, now), offer) for u in (early, late)
    }
    assert keys[early] == (0, early.pk) and keys[late] == (0, late.pk)
    assert keys[early] < keys[late]  # more hours buys no place


def test_no_early_window_for_a_cash_kind(gifts_on, make_pledge, staff_member, members):
    offer = approved(make_pledge, staff_member).offer
    (member,) = members(1)
    st = gate.standing(member, timezone.now())
    assert gate.opens_for(st, offer, True) == offer.starts_at


def test_benefits_safe_mode_hides_the_offer(gifts_on, make_pledge, staff_member, members):
    offer = approved(make_pledge, staff_member).offer
    (member,) = members(1)
    now = timezone.now()
    assert gate.refusal(gate.standing(member, now), offer, now, gate.counts(member, now), 0) == ""
    gate.set_benefits_safe(member, True)
    st = gate.standing(member, now)
    assert gate.refusal(st, offer, now, gate.counts(member, now), 0) == "benefits_safe"


def test_a_minor_is_refused_a_gift_card(gifts_on, make_pledge, staff_member, members, monkeypatch):
    offer = approved(make_pledge, staff_member).offer
    (member,) = members(1)
    monkeypatch.setattr(gate.minors, "is_minor", lambda user: True)
    now = timezone.now()
    st = gate.standing(member, now)
    assert gate.refusal(st, offer, now, gate.counts(member, now), 0) == "minor"


def test_the_amounts_lock_once_an_offer_exists(gifts_on, make_pledge, staff_member, shop_owner):
    pledge = approved(make_pledge, staff_member)
    with pytest.raises(ValidationError):
        services.change(shop_owner, pledge, total_minor=1_000_000)
    with pytest.raises(ValidationError):
        services.change(shop_owner, pledge, face_value_minor=5000)
    services.change(shop_owner, pledge, title="New words")  # words may change
    pledge.refresh_from_db()
    assert pledge.offer.state == "pending"


def test_withdrawing_ends_the_offer(gifts_on, make_pledge, staff_member, shop_owner):
    pledge = approved(make_pledge, staff_member)
    services.withdraw(shop_owner, pledge)
    pledge.offer.refresh_from_db()
    assert pledge.offer.state == "withdrawn"


def test_no_field_holds_a_card_code():
    names = {f.name for f in GivingPledge._meta.get_fields()} | {
        f.name for f in Offer._meta.get_fields()
    }
    assert not [n for n in names if any(w in n for w in ("code", "card_number", "pin", "serial"))]


def test_the_sandbox_cap_is_made_up_and_production_keeps_null():
    data = json.loads((config.SOURCE.parent / "benefits.json").read_text(encoding="utf-8"))
    assert data["cash_yearly_cap"] == {
        "USD": None,
        "ILS": None,
    }  # production: no card reaches anyone
    made = overrides.fill("benefits", json.loads(json.dumps(data)))
    assert made["cash_yearly_cap"] == {"USD": 100, "ILS": 400}
    assert json.loads(json.dumps(data))["cash_yearly_cap"]["USD"] is None
    assert config.settings().gift_amounts_enabled is False  # shipped OFF


def test_grant_kinds_still_list_item_and_service_only():
    assert grant.KINDS == ("item", "service")
