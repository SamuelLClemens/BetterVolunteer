"""Offer inventory (G4a): who may list an offer, what is checked, staff approval before release, and the G4 promise that an offer outside its dates, or not approved, never shows."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse

from apps.benefits import engine, gate, inventory
from apps.benefits.models import Offer
from apps.orgs import services as orgs
from apps.sponsors.tests.conftest import BUSINESS

from .conftest import DAY0, NOON, days

pytestmark = pytest.mark.django_db
FIELDS = {
    "kind": "item",
    "title": "Free coffee",
    "terms": "One per visit.",
    "units": 10,
    "value_per_unit": Decimal("5.00"),
    "starts_at": DAY0,
    "ends_at": DAY0 + timedelta(days=10),
}


def test_owners_and_admins_list_offers_and_nobody_else(
    shop, shop_owner, admin_user, staff_user, stranger, owner, org, pending_shop
):
    assert inventory.may_list(shop_owner, shop) and inventory.may_list(admin_user, shop)
    assert not inventory.may_list(staff_user, shop)  # on the team, but not a manager
    assert not inventory.may_list(stranger, shop)
    assert not inventory.may_list(owner, org)  # a nonprofit lists no offers
    assert not inventory.may_list(pending_shop.memberships.get().user, pending_shop)
    with pytest.raises(PermissionDenied):
        inventory.create(stranger, shop, **FIELDS)


def test_a_new_offer_is_a_draft_with_every_unit_in_stock(shop, shop_owner):
    offer = inventory.create(shop_owner, shop, **FIELDS)
    assert (offer.state, offer.stock, offer.pool, offer.currency) == ("draft", 10, 0, "USD")
    assert offer.use_by == offer.ends_at  # usable until it ends unless the business says longer


def test_an_offer_outside_the_launch_countries_is_refused(shop_owner):
    abroad = orgs.register(shop_owner, {**BUSINESS, "name": "Far Shop", "country": "other"})
    orgs.review(abroad, "approved", None)
    assert not inventory.may_list(shop_owner, abroad)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"units": 0}, "units"),
        ({"units": 100001}, "units"),
        ({"per_member_limit": 11}, "per_member_limit"),
        ({"ends_at": DAY0}, "ends_at"),
        ({"use_by": DAY0 + timedelta(days=9)}, "ends_at"),
        ({"ends_at": DAY0 + timedelta(days=400)}, "ends_at"),
        ({"metro": "tlv"}, "metro"),  # an Israeli metro for a United States business
        ({"categories": ["nonsense"]}, "categories"),
        ({"min_level": 21}, "min_level"),
        ({"kind": "cash"}, "kind"),
        ({"terms": " "}, "terms"),
        ({"value_per_unit": Decimal("-1")}, "value_per_unit"),
        ({"title": ""}, "title"),
        ({"title": "x" * 121}, "title"),  # the column holds 120
        ({"terms": "x" * 2001}, "terms"),
        ({"value_per_unit": Decimal("100000000")}, "value_per_unit"),  # the column holds 8 digits
        ({"value_per_unit": Decimal("1.239")}, "value_per_unit"),  # two decimals, never rounded
        ({"value_per_unit": Decimal("NaN")}, "value_per_unit"),
        ({"value_per_unit": "five"}, "value_per_unit"),
        ({"value_per_unit": Decimal("99999999.99"), "units": 101}, "value_per_unit"),  # ledger
        ({"per_member_limit": 32768, "units": 40000}, "per_member_limit"),  # a small integer
        ({"categories": ["grocery", "grocery"]}, "categories"),
    ],
)
def test_numbers_dates_area_and_categories_are_checked(shop, shop_owner, change, field):
    with pytest.raises(ValidationError) as refused:
        inventory.create(shop_owner, shop, **{**FIELDS, **change})
    assert field in refused.value.message_dict


def test_text_and_whole_numbers_are_accepted_as_values(shop, shop_owner):
    for given in (5, "7.5", 7.5):
        offer = inventory.create(shop_owner, shop, **{**FIELDS, "value_per_unit": given})
        assert offer.value_per_unit == Decimal(str(given))


def test_a_known_metro_and_categories_are_accepted(shop, shop_owner):
    offer = inventory.create(shop_owner, shop, **FIELDS, metro="nyc", categories=["grocery"])
    assert (offer.metro, offer.categories) == ("nyc", ["grocery"])


def test_only_staff_approve_and_only_an_offer_that_waits(shop, shop_owner, staff_member):
    offer = inventory.create(shop_owner, shop, **FIELDS)
    with pytest.raises(ValidationError):
        inventory.approve(staff_member, offer)  # still a draft
    inventory.submit(shop_owner, offer)
    with pytest.raises(PermissionDenied):
        inventory.approve(shop_owner, offer)  # the business cannot approve itself
    inventory.approve(staff_member, offer)
    offer.refresh_from_db()
    assert (offer.state, offer.decided_by) == ("approved", staff_member)
    with pytest.raises(ValidationError):
        inventory.submit(shop_owner, offer)  # numbers are fixed once sent


def test_staff_decline_with_a_reason_and_the_business_sends_it_again(
    shop, shop_owner, staff_member
):
    offer = inventory.submit(shop_owner, inventory.create(shop_owner, shop, **FIELDS))
    inventory.reject(staff_member, offer, "The terms need an expiry line.")
    assert (offer.state, offer.state_note) == ("rejected", "The terms need an expiry line.")
    inventory.submit(shop_owner, offer)
    assert (offer.state, offer.state_note) == ("pending", "")


def test_an_ended_offer_or_a_closed_business_is_not_approved(shop, shop_owner, staff_member):
    offer = inventory.submit(shop_owner, inventory.create(shop_owner, shop, **FIELDS))
    orgs.review(shop, "closed", None)
    offer.business.refresh_from_db()
    with pytest.raises(ValidationError):
        inventory.approve(staff_member, offer)


def test_an_offer_outside_its_dates_never_shows(engine_on, make_offer, members):
    (vera,) = members(1)
    later = make_offer(starts_at=days(3, 0), ends_at=days(6, 0))
    for when in (days(1), days(6, 0), days(8)):  # before it starts, the moment it ends, after
        engine.release(later, when)
        assert later not in gate.offers_for(vera, "US", when)
        assert engine.reserve(vera, later, when) == (None, "not_live")
    assert engine.release(later, days(4)) == 5  # ten units, two days left
    assert gate.offers_for(vera, "US", days(4)) == [later]


@pytest.mark.parametrize("state", ["draft", "pending", "rejected", "withdrawn"])
def test_an_offer_staff_have_not_approved_never_shows(
    engine_on, make_offer, members, staff_member, shop_owner, state
):
    (vera,) = members(1)
    offer = make_offer(state="pending" if state != "draft" else "draft")
    if state == "rejected":
        inventory.reject(staff_member, offer, "No.")
    if state == "withdrawn":
        inventory.withdraw(shop_owner, offer)
    Offer.objects.filter(pk=offer.pk).update(stock=0, pool=10)  # even with units in the pool
    assert gate.offers_for(vera, "US", NOON) == []
    assert engine.reserve(vera, offer, NOON) == (None, "not_live")


def test_staff_read_the_engine_in_the_admin_and_approve_what_waits(
    client, make_offer, staff_member
):
    staff_member.is_superuser = True
    staff_member.save(update_fields=["is_superuser"])
    client.force_login(staff_member)
    offer = make_offer(state="pending")
    for name in ("offer", "reservation", "ledgerentry"):
        assert client.get(reverse(f"admin:benefits_{name}_changelist")).status_code == 200
    url = reverse("admin:benefits_offer_changelist")
    client.post(url, {"action": "approve_selected", "_selected_action": [offer.pk]})
    offer.refresh_from_db()
    assert offer.state == "approved"
