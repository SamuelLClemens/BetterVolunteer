"""The business team's pledge pages (BZ4): 404 while the switch is off and for a nonprofit; owners and admins make, change, send and withdraw; the rest of the team only reads; a stranger gets nothing."""

import pytest

from apps.giving import services
from apps.giving.models import GivingPledge

pytestmark = pytest.mark.django_db
FORM = {
    "kind": "item",
    "title": "A free shirt",
    "terms": "One per member.",
    "units": "40",
    "audience": "all",
    "level": "0",
    "metro": "",
}


def url(name, org, *args):
    from django.urls import reverse

    return reverse(f"giving:{name}", kwargs={"org": org.slug, **({"pk": args[0]} if args else {})})


def test_every_page_is_404_while_the_switch_is_off(
    client, shop, shop_owner, make_pledge, monkeypatch
):
    pledge = make_pledge()
    from dataclasses import replace

    from apps.giving import config

    base = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(base, pledges_enabled=False))
    client.force_login(shop_owner)
    for name, args in (("manage", ()), ("new", ()), ("edit", (pledge.pk,))):
        assert client.get(url(name, shop, *args)).status_code == 404
    for name in ("submit", "withdraw"):
        assert client.post(url(name, shop, pledge.pk)).status_code == 404
    assert client.post(url("new", shop), FORM).status_code == 404
    assert GivingPledge.objects.count() == 1


def test_a_nonprofit_has_no_giving_pages(client, org, owner, giving_on):
    client.force_login(owner)
    assert client.get(url("manage", org)).status_code == 404
    assert client.post(url("new", org), FORM).status_code == 404


def test_a_stranger_and_a_visitor_get_nothing(client, shop, stranger, giving_on):
    assert client.get(url("manage", shop)).status_code in (302, 404)
    client.force_login(stranger)
    assert client.get(url("manage", shop)).status_code == 404


def test_the_owner_makes_changes_sends_and_withdraws(client, shop, shop_owner, giving_on):
    client.force_login(shop_owner)
    assert client.get(url("manage", shop)).status_code == 200
    assert client.get(url("new", shop)).status_code == 200
    assert client.post(url("new", shop), FORM).status_code == 302
    pledge = GivingPledge.objects.get()
    assert (pledge.state, pledge.units, pledge.country) == ("draft", 40, "US")
    assert client.post(url("edit", shop, pledge.pk), {**FORM, "units": "60"}).status_code == 302
    client.post(url("submit", shop, pledge.pk))
    pledge.refresh_from_db()
    assert (pledge.state, pledge.units) == ("pending", 60)
    client.post(url("withdraw", shop, pledge.pk))
    pledge.refresh_from_db()
    assert pledge.state == "withdrawn"


def test_the_form_shows_a_refusal_next_to_the_words(client, shop, shop_owner, giving_on):
    client.force_login(shop_owner)
    reply = client.post(url("new", shop), {**FORM, "terms": "We pay $15 per hour you volunteer."})
    assert reply.status_code == 200
    assert not GivingPledge.objects.exists()


def test_an_admin_acts_and_staff_only_read(client, shop, admin_user, staff_user, giving_on):
    client.force_login(staff_user)
    assert client.get(url("manage", shop)).status_code == 200
    client.post(url("new", shop), FORM)
    assert not GivingPledge.objects.exists()
    client.force_login(admin_user)
    client.post(url("new", shop), FORM)
    assert GivingPledge.objects.count() == 1


def test_a_pledge_of_another_business_is_not_reachable_through_this_one(
    client, shop, shop_owner, second_shop, giving_on
):
    other = services.create(shop_owner, second_shop, kind="item", title="x", terms="t", units=1)
    client.force_login(shop_owner)
    assert client.get(url("edit", shop, other.pk)).status_code == 404
    assert client.post(url("withdraw", shop, other.pk)).status_code == 404
