"""Caps (G5): a member at the offer's per-member limit, at their monthly cap or at the yearly cash-equivalent cap gets nothing more; a unit that expired counts toward nothing; gift cards reach nobody until counsel's yearly cap is set."""

from datetime import timedelta
from decimal import Decimal

import pytest

from apps.benefits import engine

from .conftest import DAY0, NOON

pytestmark = pytest.mark.django_db
NEXT_MONTH = (DAY0.replace(day=1) + timedelta(days=32)).replace(day=1, hour=12)


def released(offer, when=NOON):
    engine.release(offer, when)
    offer.refresh_from_db()
    return offer


def test_a_member_at_the_offers_limit_gets_nothing_more(engine_on, make_offer, members):
    (vera,) = members(1, hours=60)  # level 4: two claims a month
    offer = released(make_offer(units=30))  # three units released today
    assert engine.claim_offer(vera, offer, NOON)[1] == ""
    assert engine.reserve(vera, offer, NOON) == (None, "offer_limit")
    assert engine.allocate(offer, NOON, [vera]) == 0


def test_a_member_at_the_monthly_cap_gets_nothing(engine_on, make_offer, members):
    vera, walt = members(2)  # level 1: one claim a month
    first = released(make_offer(title="Coffee"))
    long = {"ends_at": DAY0 + timedelta(days=60), "use_by": DAY0 + timedelta(days=70)}
    second = released(make_offer(title="Bread", **long))
    assert engine.claim_offer(vera, first, NOON)[1] == ""
    assert engine.reserve(vera, second, NOON) == (None, "monthly_cap")
    assert engine.allocate(second, NOON, [vera, walt]) == 1  # the unit went to Walt
    assert second.reservations.get().member == walt
    later = released(second, NEXT_MONTH)
    assert engine.reserve(vera, later, NEXT_MONTH)[1] == ""  # a new month, a new claim


def test_a_unit_that_expired_counts_toward_no_cap(engine_on, make_offer, members):
    (vera,) = members(1)
    first = released(make_offer(title="Coffee"))
    second = released(make_offer(title="Bread"))
    hold, _why = engine.reserve(vera, first, NOON)
    assert engine.expire(hold.expires_at) == 1
    assert engine.reserve(vera, second, hold.expires_at)[1] == ""


def test_gift_cards_reach_nobody_until_a_yearly_cap_is_set(switch, make_offer, members):
    switch(enabled=True)  # the file's caps: none set
    (vera,) = members(1)
    card = released(make_offer(kind="gift_card", value_per_unit=Decimal("10")))
    assert engine.reserve(vera, card, NOON) == (None, "cash_cap")
    item = released(make_offer(title="Coffee"))
    assert engine.reserve(vera, item, NOON)[1] == ""  # goods are not cash equivalents


def test_the_yearly_cap_stops_cash_equivalents_at_the_amount(switch, make_offer, members):
    switch(enabled=True, cash_yearly_cap={"USD": Decimal("50"), "ILS": None})
    (vera,) = members(1, hours=1640)  # level 18: five claims a month
    value = {"kind": "gift_card", "value_per_unit": Decimal("30")}
    first = released(make_offer(title="Card A", **value))
    second = released(make_offer(title="Card B", **value))
    assert engine.claim_offer(vera, first, NOON)[1] == ""
    assert engine.reserve(vera, second, NOON) == (None, "cash_cap")  # 30 + 30 is over 50
    small = released(make_offer(title="Card C", kind="gift_card", value_per_unit=Decimal("20")))
    assert engine.reserve(vera, small, NOON)[1] == ""  # 30 + 20 is exactly 50
