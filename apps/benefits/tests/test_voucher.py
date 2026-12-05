"""Vouchers (D3): a claimed unit is shown with a signed code that holds no name; a team member of the business records it once, and a second recording is rejected; another business, a stranger, the member and a code that was altered are all refused; a used or ended voucher shows no code; every page answers 404 while `vouchers_enabled` is false and works while the engine is off."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.benefits import engine, ledger, voucher
from apps.benefits.models import Offer, Reservation
from apps.rewards import pledges

from .conftest import NOON, released


@pytest.fixture
def vouchers_on(switch):
    switch(vouchers_enabled=True)  # the engine itself stays off: a claimed unit is still usable


@pytest.fixture
def unit(engine_on, make_offer, members):
    """Vera's claimed unit of Corner Shop's free coffee."""
    (vera,) = members(1)
    offer = released(make_offer())
    hold, _why = engine.claim_offer(vera, offer, NOON)
    return hold


def qr_text(html):
    """The page between the QR box and the code: what a camera or a pasted link carries."""
    return html.split("check-qr", 1)[1].split("</details>", 1)[0]


def show(hold):
    return reverse("benefits:voucher", args=[hold.pk])


def redeem_page(hold):
    return reverse("benefits:redeem_unit", args=[voucher.make_token(hold)])


def test_every_page_is_404_while_the_switch_is_off(client, unit, staff_user):
    token = voucher.make_token(unit)
    client.force_login(unit.member)
    assert client.get(show(unit)).status_code == 404
    client.force_login(staff_user)
    assert client.get(reverse("benefits:redeem")).status_code == 404
    assert client.get(redeem_page(unit)).status_code == 404
    assert client.post(redeem_page(unit)).status_code == 404
    assert Reservation.objects.get(pk=unit.pk).state == "claimed"
    assert token  # the code can be made, but nothing answers to it


def test_the_member_sees_a_qr_code_and_a_code_with_no_name_in_it(client, unit, vouchers_on):
    client.force_login(unit.member)
    page = client.get(show(unit))
    assert page.status_code == 200
    html = page.content.decode()
    token = voucher.make_token(unit)
    assert token in html and "<svg" in html and "Free coffee" in html
    assert unit.member.email not in token and unit.member.display_name not in token
    assert unit.member.email not in qr_text(html)
    assert voucher.hold_for(token).pk == unit.pk


def test_a_voucher_is_found_only_by_its_member(client, unit, vouchers_on, stranger):
    client.force_login(stranger)
    assert client.get(show(unit)).status_code == 404
    client.logout()
    assert client.get(show(unit)).status_code == 302  # a visitor is sent to sign in


def test_the_cashier_records_it_once_and_a_second_recording_is_rejected(
    client, unit, vouchers_on, staff_user
):
    client.force_login(staff_user)
    # A name like "M1" can occur inside a file hash on the page, so the member gets one that cannot.
    unit.member.display_name = "Zelda Quillfeather"
    unit.member.save(update_fields=["display_name"])
    page = client.get(redeem_page(unit))
    assert page.status_code == 200 and "Record as used" in page.content.decode()
    assert unit.member.display_name not in page.content.decode()
    done = client.post(redeem_page(unit), follow=True)
    assert "Recorded as used: Free coffee." in done.content.decode()
    again = client.post(redeem_page(unit), follow=True)
    assert "already used" in again.content.decode()
    offer = Offer.objects.get(pk=unit.offer_id)
    assert (offer.redeemed, offer.claimed) == (1, 0)  # one use, not two
    assert ledger.audit() == {}
    assert "Already used" in client.get(redeem_page(unit)).content.decode()


def test_the_second_recording_is_rejected_by_the_engine_too(unit, staff_user, vouchers_on):
    assert voucher.redeem(staff_user, unit) == (True, "")
    done, why = voucher.redeem(staff_user, unit)
    assert not done and "already used" in why


def test_only_the_team_of_that_business_can_record_it(
    client, unit, vouchers_on, stranger, second_shop
):
    client.force_login(stranger)
    assert client.get(redeem_page(unit)).status_code == 404  # told nothing about the offer
    client.post(redeem_page(unit))
    assert Reservation.objects.get(pk=unit.pk).state == "claimed"
    from apps.orgs.models import Membership

    Membership.objects.create(org=second_shop, user=stranger, role="owner")
    assert client.get(redeem_page(unit)).status_code == 404  # another business's team
    client.post(redeem_page(unit))
    assert Reservation.objects.get(pk=unit.pk).state == "claimed"


def test_a_member_cannot_record_their_own_voucher(client, unit, vouchers_on, shop):
    from apps.orgs.models import Membership

    Membership.objects.create(org=shop, user=unit.member, role="staff")
    client.force_login(unit.member)
    page = client.get(redeem_page(unit))
    assert "cannot record your own" in page.content.decode()
    client.post(redeem_page(unit))
    assert Reservation.objects.get(pk=unit.pk).state == "claimed"


def test_an_altered_or_unknown_code_is_not_valid(client, unit, vouchers_on, staff_user):
    client.force_login(staff_user)
    token = voucher.make_token(unit)
    for bad in (token[:-1] + ("a" if token[-1] != "a" else "b"), "9999:abc", "nonsense", "5"):
        page = client.get(reverse("benefits:redeem_unit", args=[bad]))
        assert page.status_code == 400
        assert "Not a valid voucher" in page.content.decode()
    assert voucher.hold_for("") is None


def test_pasting_the_whole_link_or_the_bare_code_finds_the_voucher(
    client, unit, vouchers_on, staff_user
):
    client.force_login(staff_user)
    token = voucher.make_token(unit)
    for text in (token, f"https://bettervolunteer.org/en/rewards/redeem/{token}/", f" {token} "):
        found = client.get(reverse("benefits:redeem"), {"code": text})
        assert found.status_code == 302 and found["Location"].endswith(f"/redeem/{token}/")
    assert client.get(reverse("benefits:redeem")).status_code == 200


def test_a_voucher_past_its_use_by_time_is_refused_and_shows_no_code(
    client, unit, vouchers_on, staff_user
):
    Offer.objects.filter(pk=unit.offer_id).update(
        starts_at=NOON - timedelta(days=40),
        ends_at=NOON - timedelta(days=31),
        use_by=NOON - timedelta(days=30),
    )
    unit.refresh_from_db()
    client.force_login(staff_user)
    assert voucher.status(Reservation.objects.get(pk=unit.pk)) == "ended"
    refused = client.post(redeem_page(unit), follow=True)
    assert "past its use-by time" in refused.content.decode()
    assert Reservation.objects.get(pk=unit.pk).state == "claimed"
    client.force_login(unit.member)
    html = client.get(show(unit)).content.decode()
    assert "Ended" in html and 'class="check-qr"' not in html
    assert voucher.make_token(unit) not in html


def test_a_used_voucher_shows_used_and_no_code(client, unit, vouchers_on, staff_user):
    engine.redeem(staff_user, unit)
    client.force_login(unit.member)
    html = client.get(show(unit)).content.decode()
    assert "recorded as used" in html and voucher.make_token(unit) not in html


def test_for_you_links_to_the_voucher_only_while_the_switch_is_on(
    client, unit, vouchers_on, switch
):
    client.force_login(unit.member)
    assert show(unit) in client.get("/en/rewards/").content.decode()
    switch(vouchers_enabled=False)
    assert show(unit) not in client.get("/en/rewards/").content.decode()


def test_the_scan_and_offers_pages_point_to_the_redeem_page_only_when_on(
    client, shop, shop_owner, vouchers_on, switch
):
    pledges.take(
        shop_owner,
        shop,
        category="grocery",
        address="1 Main Street, Austin",
        latitude=Decimal("30.267200"),
        longitude=Decimal("-97.743100"),
    )
    client.force_login(shop_owner)
    scan = reverse("rewards:scan", kwargs={"org": shop.slug})
    assert reverse("benefits:redeem") in client.get(scan).content.decode()
    switch(vouchers_enabled=False)
    assert reverse("benefits:redeem") not in client.get(scan).content.decode()
