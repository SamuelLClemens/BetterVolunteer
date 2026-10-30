"""The business pledge (G3): who may take it and end it, what it records, and the pledge screen for each kind of visitor (anonymous, other business, nonprofit, staff, owner)."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.orgs import services as orgs
from apps.orgs.models import Membership
from apps.rewards import pledges
from apps.rewards.models import Pledge

from .conftest import PIN

pytestmark = pytest.mark.django_db
SHOP = {"category": "grocery", "address": "1 Main Street, Austin", **PIN}


def offers(shop):
    return reverse("rewards:offers", kwargs={"org": shop.slug})


def form(**changes):
    return {
        "category": "grocery",
        "address": "1 Main Street, Austin",
        "pin": "30.2672, -97.7431",
        "accept": "on",
        **changes,
    }


def test_the_owner_takes_the_pledge_at_the_base_discount(shop, shop_owner):
    pledge = pledges.take(shop_owner, shop, **SHOP)
    assert pledge.live and pledge.discount_percent == 5 and pledge.accepted_by == shop_owner
    assert pledges.current(shop) == pledge


def test_an_admin_may_take_it_but_staff_a_stranger_and_a_nonprofit_may_not(
    shop, admin_user, staff_user, stranger, org, owner
):
    assert pledges.may_pledge(admin_user, shop)
    for person in (staff_user, stranger):
        assert not pledges.may_pledge(person, shop)
        with pytest.raises(orgs.RuleError):
            pledges.take(person, shop, **SHOP)
    assert not pledges.may_pledge(owner, org)  # a nonprofit has nothing to pledge
    assert not Pledge.objects.exists()


def test_a_business_waiting_for_approval_may_pledge_but_a_rejected_one_may_not(
    pending_shop, shop_owner
):
    owner_of_pending = Membership.objects.get(org=pending_shop).user
    assert pledges.may_pledge(owner_of_pending, pending_shop)
    orgs.review(pending_shop, "rejected", None, "no")
    assert not pledges.may_pledge(owner_of_pending, pending_shop)


def test_an_unknown_category_is_refused(shop, shop_owner):
    with pytest.raises(orgs.RuleError):
        pledges.take(shop_owner, shop, **{**SHOP, "category": "casino"})


def test_changing_the_shop_keeps_the_terms_as_accepted(pledged, shop_owner):
    before = pledges.current(pledged)
    pledges.take(shop_owner, pledged, **{**SHOP, "address": "9 Side Street, Austin"})
    after = pledges.current(pledged)
    assert after.address == "9 Side Street, Austin"
    assert (after.accepted_at, after.discount_percent) == (before.accepted_at, 5)


def test_ending_keeps_the_row_and_taking_again_accepts_the_terms_again(pledged, shop_owner):
    first = pledges.current(pledged).accepted_at
    pledges.end(shop_owner, pledged)
    assert not pledges.current(pledged).live
    with pytest.raises(orgs.RuleError):
        pledges.end(shop_owner, pledged)  # nothing left to end
    pledges.take(shop_owner, pledged, **SHOP)
    again = pledges.current(pledged)
    assert again.live and again.accepted_at > first and Pledge.objects.count() == 1


def test_only_an_owner_or_admin_ends_it(pledged, staff_user, stranger):
    for person in (staff_user, stranger):
        with pytest.raises(orgs.RuleError):
            pledges.end(person, pledged)
    assert pledges.current(pledged).live


def test_a_visitor_is_sent_to_log_in(client, pledged):
    response = client.get(offers(pledged))
    assert response.status_code == 302 and "/login/" in response["Location"]


def test_another_business_owner_and_a_nonprofit_manager_get_a_404(client, pledged, owner, org):
    client.force_login(owner)  # runs City Shelter, not Corner Shop
    assert client.get(offers(pledged)).status_code == 404
    assert client.get(offers(org)).status_code == 404  # a nonprofit has no pledge page


def test_the_owner_sees_the_terms_and_takes_the_pledge_with_one_form(client, shop, shop_owner):
    client.force_login(shop_owner)
    page = client.get(offers(shop)).content.decode()
    assert "Take the pledge in two minutes" in page and "5%" in page and 'name="accept"' in page
    assert "off at Corner Shop." in page  # the business is named in the sentence
    done = client.post(offers(shop), form())
    assert done.status_code == 302 and pledges.current(shop).live


def test_the_pledge_needs_the_tick_and_a_real_pin(client, shop, shop_owner):
    client.force_login(shop_owner)
    no_tick = client.post(offers(shop), form(accept=""))
    assert "Tick the box to take the pledge." in no_tick.content.decode()
    bad_pin = client.post(offers(shop), form(pin="the corner"))
    assert "latitude, then longitude" in bad_pin.content.decode()
    assert pledges.current(shop) is None


def test_a_taken_pledge_asks_for_no_tick_and_offers_scan_and_an_end(client, pledged, shop_owner):
    client.force_login(shop_owner)
    page = client.get(offers(pledged)).content.decode()
    assert "You are on the pledge" in page and 'name="accept"' not in page
    assert reverse("rewards:scan", kwargs={"org": pledged.slug}) in page
    changed = client.post(offers(pledged), form(accept="", address="5 Elm Street"))
    assert changed.status_code == 302 and pledges.current(pledged).address == "5 Elm Street"
    client.post(offers(pledged), {"action": "end"})
    assert not pledges.current(pledged).live


def test_staff_read_the_page_but_cannot_change_it(client, pledged, staff_user):
    client.force_login(staff_user)
    page = client.get(offers(pledged)).content.decode()
    assert "You are on the pledge" in page and "<form" not in page.split("<main")[1].split(
        "</main>"
    )[0].replace('<form method="post" action="/en/logout', "")
    assert client.post(offers(pledged), {"action": "end"}).status_code == 403
    assert pledges.current(pledged).live


def test_the_dashboard_offers_the_pledge_and_then_scan(client, shop, shop_owner):
    client.force_login(shop_owner)
    dashboard = reverse("orgs:dashboard", kwargs={"org": shop.slug})
    before = client.get(dashboard).content.decode()
    assert "Take the pledge" in before and offers(shop) in before
    pledges.take(shop_owner, shop, **SHOP)
    after = client.get(dashboard).content.decode()
    assert "Scan a member card" in after and "Take the pledge" not in after


def test_the_business_menu_has_offers_and_scan(client, shop, shop_owner):
    client.force_login(shop_owner)
    page = client.get(reverse("orgs:dashboard", kwargs={"org": shop.slug})).content.decode()
    assert reverse("rewards:scan", kwargs={"org": shop.slug}) in page and offers(shop) in page


def test_the_pin_is_stored_as_typed(shop, shop_owner):
    pledges.take(
        shop_owner,
        shop,
        **{**SHOP, "latitude": Decimal("32.0853"), "longitude": Decimal("34.7818")},
    )
    assert str(pledges.current(shop).latitude) == "32.085300"
