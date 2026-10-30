"""Scan (G3): an Active member's card records one redemption; an inactive, expired, tampered, own or twice-used card is refused; the amount is optional and checked; the business sees when and how much, never who."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.levels.tests.conftest import give_hours
from apps.orgs import services as orgs
from apps.rewards import pledges, scan
from apps.rewards.models import Redemption

from .conftest import link_for

pytestmark = pytest.mark.django_db


def scan_url(shop):
    return reverse("rewards:scan", kwargs={"org": shop.slug})


def test_an_active_card_records_one_redemption_with_the_pledged_discount(
    pledged, shop_owner, active_member
):
    done = scan.record(shop_owner, pledged, link_for(active_member), "24.50")
    assert Redemption.objects.count() == 1
    assert (done.discount_percent, done.purchase_cents, done.currency) == (5, 2450, "USD")
    assert done.user == active_member and done.recorded_by == shop_owner


def test_the_total_is_optional_and_the_currency_follows_the_country(
    pledged, shop_owner, active_member
):
    done = scan.record(shop_owner, pledged, link_for(active_member))
    assert (done.purchase_cents, done.currency) == (None, "")
    assert scan.CURRENCY == {"IL": "ILS", "US": "USD"}


def test_the_whole_link_or_the_bare_code_both_work(pledged, shop_owner, active_member):
    token = link_for(active_member)
    done = scan.record(shop_owner, pledged, f"https://bettervolunteer.org/v/{token}")
    assert done.token_issued and scan.token_in(f" /v/{token}/ ") == token


def test_a_member_who_is_not_active_is_refused_and_nothing_is_recorded(
    pledged, shop_owner, volunteer, org
):
    give_hours(volunteer, org, 7)  # one hour short of Active
    with pytest.raises(orgs.RuleError, match="not Active"):
        scan.record(shop_owner, pledged, link_for(volunteer))
    old = give_hours(volunteer, org, 20, first_day=400)  # long ago: outside the window
    assert old is None and not Redemption.objects.exists()


def test_expired_tampered_and_unknown_cards_are_refused(pledged, shop_owner, active_member):
    stale = link_for(active_member, timezone.now() - timedelta(minutes=11))
    with pytest.raises(orgs.RuleError, match="expired"):
        scan.record(shop_owner, pledged, stale)
    for bad in (link_for(active_member)[:-3] + "xyz", "", "not-a-card"):
        with pytest.raises(orgs.RuleError, match="not recognised"):
            scan.record(shop_owner, pledged, bad)
    assert not Redemption.objects.exists()


def test_one_card_link_records_once_but_a_fresh_link_may_record_again(
    pledged, shop_owner, active_member
):
    now = timezone.now()
    token = link_for(active_member, now - timedelta(seconds=30))
    scan.record(shop_owner, pledged, token)
    with pytest.raises(orgs.RuleError, match="already recorded"):
        scan.record(shop_owner, pledged, token)  # a double tap
    scan.record(shop_owner, pledged, link_for(active_member, now))
    assert Redemption.objects.count() == 2


def test_nobody_records_their_own_card(pledged, shop_owner):
    give_hours(shop_owner, pledged, 8)  # Bea volunteers too, and is Active
    with pytest.raises(orgs.RuleError, match="your own card"):
        scan.record(shop_owner, pledged, link_for(shop_owner))


def test_any_team_member_may_scan_but_nobody_else(pledged, staff_user, stranger, active_member):
    assert scan.record(staff_user, pledged, link_for(active_member)).recorded_by == staff_user
    with pytest.raises(orgs.RuleError, match="team"):
        scan.record(
            stranger, pledged, link_for(active_member, timezone.now() + timedelta(seconds=1))
        )


def test_a_business_without_a_live_pledge_or_approval_cannot_scan(
    shop, pending_shop, shop_owner, active_member
):
    with pytest.raises(orgs.RuleError, match="pledge"):
        scan.record(shop_owner, shop, link_for(active_member))  # approved, no pledge
    owner_of_pending = pending_shop.memberships.get().user
    pledges.take(
        owner_of_pending,
        pending_shop,
        category="food",
        address="2 Oak Street",
        latitude=1,
        longitude=1,
    )
    with pytest.raises(orgs.RuleError, match="approved"):
        scan.record(owner_of_pending, pending_shop, link_for(active_member))
    assert not Redemption.objects.exists()


def test_an_ended_pledge_stops_scan(pledged, shop_owner, active_member):
    pledges.end(shop_owner, pledged)
    with pytest.raises(orgs.RuleError, match="pledge"):
        scan.record(shop_owner, pledged, link_for(active_member))


@pytest.mark.parametrize(
    ("typed", "cents"),
    [
        ("24.50", 2450),
        ("24,50", 2450),
        ("7", 700),
        (" 0.99 ", 99),
        ("", None),
        ("10000", 1_000_000),
    ],
)
def test_the_total_is_read_as_money(typed, cents):
    assert scan.parse_amount(typed) == cents


@pytest.mark.parametrize("typed", ["0", "-3", "abc", "1.234", "10001", "nan", "inf", "1e3"])
def test_a_wrong_total_is_refused(typed):
    with pytest.raises(orgs.RuleError):
        scan.parse_amount(typed)


def test_a_visitor_is_sent_to_log_in_and_a_stranger_gets_a_404(client, pledged, stranger):
    assert client.get(scan_url(pledged)).status_code == 302
    client.force_login(stranger)
    assert client.get(scan_url(pledged)).status_code == 404


def test_a_nonprofit_has_no_scan_page(client, org, owner):
    client.force_login(owner)
    assert client.get(reverse("rewards:scan", kwargs={"org": org.slug})).status_code == 404


def test_the_page_shows_active_and_records_and_then_lists_it_without_a_name(
    client, pledged, staff_user, active_member
):
    client.force_login(staff_user)
    token = link_for(active_member)
    page = client.get(scan_url(pledged), {"code": token}).content.decode()
    assert "Active" in page and "Give this member" in page and "Record the discount" in page
    assert active_member.display_name not in page and active_member.email not in page
    done = client.post(scan_url(pledged), {"code": token, "amount": "12.00"})
    assert done.status_code == 302
    listing = client.get(scan_url(pledged)).content.decode()
    assert "12.00 USD" in listing and "5%" in listing and active_member.display_name not in listing
    twice = client.post(scan_url(pledged), {"code": token, "amount": ""})
    assert "already recorded" in twice.content.decode() and Redemption.objects.count() == 1


def test_the_page_says_not_active_and_offers_no_button(client, pledged, staff_user, volunteer):
    client.force_login(staff_user)
    page = client.get(scan_url(pledged), {"code": link_for(volunteer)}).content.decode()
    assert (
        "Not active" in page
        and "Nothing was recorded" in page
        and "Record the discount" not in page
    )


def test_a_wrong_total_keeps_the_card_on_screen(client, pledged, staff_user, active_member):
    client.force_login(staff_user)
    token = link_for(active_member)
    page = client.post(scan_url(pledged), {"code": token, "amount": "lots"}).content.decode()
    assert "Type the purchase total as a number" in page and "Record the discount" in page
    assert not Redemption.objects.exists()


def test_a_business_without_the_pledge_is_sent_to_take_it(client, shop, shop_owner):
    client.force_login(shop_owner)
    page = client.get(scan_url(shop)).content.decode()
    assert "Scan opens when you have taken the pledge" in page
    assert reverse("rewards:offers", kwargs={"org": shop.slug}) in page


def test_a_camera_scan_leaves_a_record_button_for_the_businesses_team_only(
    client, pledged, staff_user, active_member, stranger, second_volunteer, org
):
    token = link_for(active_member)
    check = reverse("card_verify", args=[token])
    record = f"{scan_url(pledged)}?code="
    assert record not in client.get(check).content.decode()  # a visitor
    client.force_login(stranger)
    assert record not in client.get(check).content.decode()  # signed in, no business
    client.force_login(staff_user)
    page = client.get(check).content.decode()
    assert record in page and "Record the discount at Corner Shop" in page
    give_hours(second_volunteer, org, 2)
    lapsed = client.get(reverse("card_verify", args=[link_for(second_volunteer)])).content.decode()
    assert record not in lapsed  # Not active: nothing to record


def test_the_data_export_lists_the_members_redemptions_without_the_cashier(
    pledged, shop_owner, active_member
):
    scan.record(shop_owner, pledged, link_for(active_member), "9.99")
    rows = scan.export(active_member)
    assert rows[0]["business"] == "Corner Shop" and rows[0]["purchase"] == "9.99"
    assert "recorded_by" not in rows[0] and scan.export(shop_owner) is None


def test_deleting_the_member_keeps_the_business_record_without_a_person(
    pledged, shop_owner, active_member
):
    scan.record(shop_owner, pledged, link_for(active_member))
    active_member.delete()
    row = Redemption.objects.get()
    assert row.user is None and row.discount_percent == 5
