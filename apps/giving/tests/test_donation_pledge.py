"""A donation pledge to running costs (BZ8a): a record only. Once or yearly, a name only on opt-in, "Supports Better Volunteer" only after staff mark it received outside the site, never an amount, and no Pay control while the payment gate is shut."""

from dataclasses import replace

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse

from apps.core import launch
from apps.giving import config, pay, public, services

pytestmark = pytest.mark.django_db

DONATION = {
    "kind": "donation",
    "title": "Running costs",
    "terms": "A yearly gift. Made-up terms.",
    "total_minor": 123_456,
    "units": None,
    "audience": "all",
    "level": 0,
    "cadence": "yearly",
    "show_name": True,
}


@pytest.fixture
def donation_on(giving_on, monkeypatch):
    base = config.settings()
    monkeypatch.setattr(
        config,
        "settings",
        lambda: replace(base, pledges_enabled=True, donation_pledges_enabled=True),
    )


@pytest.fixture
def boss(staff_member):
    staff_member.is_superuser = True
    staff_member.save(update_fields=["is_superuser"])
    return staff_member


def page(client, shop):
    return client.get(f"/en/o/{shop.slug}/").content.decode()


def test_a_donation_states_how_often_and_opts_in_to_a_name(shop, shop_owner, donation_on):
    pledge = services.create(shop_owner, shop, **DONATION)
    assert (pledge.cadence, pledge.show_name, pledge.currency) == ("yearly", True, "USD")


def test_with_the_switch_on_the_way_it_recurs_is_required(shop, shop_owner, donation_on):
    with pytest.raises(ValidationError):
        services.create(shop_owner, shop, **{**DONATION, "cadence": ""})
    with pytest.raises(ValidationError):
        services.create(shop_owner, shop, **{**DONATION, "cadence": "monthly"})


def test_only_a_donation_has_a_cadence_or_a_name(shop, shop_owner, donation_on):
    with pytest.raises(ValidationError):
        services.create(
            shop_owner, shop, kind="item", title="Shirt", terms="t", units=5, cadence="once"
        )
    with pytest.raises(ValidationError):
        services.create(
            shop_owner, shop, kind="item", title="Shirt", terms="t", units=5, show_name=True
        )


def test_only_staff_who_are_superusers_mark_it_received(
    shop, shop_owner, make_pledge, staff_member, boss, donation_on
):
    pledge = make_pledge("approved", staff=boss, **DONATION)
    with pytest.raises(PermissionDenied):
        services.mark_paid(shop_owner, pledge)
    with pytest.raises(PermissionDenied):
        services.mark_paid(staff_member.__class__(is_superuser=False), pledge)
    assert services.received(pledge) is False
    services.mark_paid(boss, pledge, "Received.")
    assert services.received(pledge) is True
    waiting = make_pledge("pending", **DONATION)
    with pytest.raises(ValidationError):
        services.mark_paid(boss, waiting)
    item = make_pledge("approved", staff=boss)
    with pytest.raises(ValidationError):
        services.mark_paid(boss, item)


def test_the_name_shows_only_when_opted_in_approved_and_received(
    client, shop, make_pledge, boss, donation_on
):
    pledge = make_pledge("approved", staff=boss, **DONATION)
    assert public.supports(shop) is False
    assert "Supports Better Volunteer" not in page(client, shop)  # promised, never received
    services.mark_paid(boss, pledge)
    html = page(client, shop)
    assert public.supports(shop) is True and "Supports Better Volunteer" in html
    assert "1,234" not in html and "Running costs" not in html  # no amount, no private words


def test_a_donor_who_did_not_opt_in_is_never_named(client, shop, make_pledge, boss, donation_on):
    pledge = make_pledge("approved", staff=boss, **{**DONATION, "show_name": False})
    services.mark_paid(boss, pledge)
    assert public.supports(shop) is False
    assert "Supports Better Volunteer" not in page(client, shop)


def test_while_the_switch_is_off_nothing_is_named(client, shop, make_pledge, boss, giving_on):
    pledge = make_pledge("approved", staff=boss, **{**DONATION, "cadence": ""})
    services.mark_paid(boss, pledge)
    assert public.supports(shop) is False
    assert "Supports Better Volunteer" not in page(client, shop)


def test_the_team_sees_pledged_then_received_and_no_pay_control(
    client, shop, shop_owner, make_pledge, boss, donation_on
):
    assert launch.numbers().money_donations_open is False and pay.is_open() is False
    pledge = make_pledge("approved", staff=boss, **DONATION)
    client.force_login(shop_owner)
    url = reverse("giving:manage", kwargs={"org": shop.slug})
    html = client.get(url).content.decode()
    assert "nothing has been received yet" in html and "A donation buys nothing" in html
    for word in ("/donate/money/", "Apple Pay", "Google Pay", "Pay now", ">Pay<"):
        assert word not in html
    services.mark_paid(boss, pledge)
    assert "marked this received outside the site" in client.get(url).content.decode()


def test_the_admin_marks_received_and_lists_it(client, boss, shop, make_pledge, donation_on):
    pledge = make_pledge("approved", staff=boss, **DONATION)
    client.force_login(boss)
    response = client.post(
        "/en/admin/giving/givingpledge/",
        {"action": "mark_received", "_selected_action": [pledge.pk]},
        follow=True,
    )
    assert response.status_code == 200 and services.received(pledge)
    assert "Received outside the site" in response.content.decode()
