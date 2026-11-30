"""What a business page shows of its pledges (BZ4): an approved one with its words under "Stated by the business"; nothing of any other state, of an ended pledge, or while the switch is off."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.giving import config, public, services

pytestmark = pytest.mark.django_db


def page(client, shop):
    return client.get(f"/en/o/{shop.slug}/").content.decode()


def test_an_approved_pledge_shows_its_words_as_stated_by_the_business(
    client, shop, make_pledge, staff_member
):
    make_pledge(
        "approved", staff=staff_member, title="A free shirt", terms="One per member, in store."
    )
    html = page(client, shop)
    assert "A free shirt" in html
    assert "One per member, in store." in html
    assert "Stated by the business" in html
    assert "For members at level 1 and above" in html


@pytest.mark.parametrize("state", ["draft", "pending"])
def test_a_draft_or_waiting_pledge_shows_nothing(client, shop, make_pledge, state):
    make_pledge(state)
    assert "A free shirt" not in page(client, shop)


def test_a_rejected_a_withdrawn_and_an_ended_pledge_show_nothing(
    client, shop, shop_owner, make_pledge, staff_member
):
    rejected = make_pledge("pending", title="Rejected one")
    services.reject(staff_member, rejected, "No.")
    withdrawn = make_pledge("approved", staff=staff_member, title="Withdrawn one")
    services.withdraw(shop_owner, withdrawn)
    ended = make_pledge("approved", staff=staff_member, title="Ended one")
    ended.ends_on = timezone.localdate() - timedelta(days=1)
    ended.save(update_fields=["ends_on"])
    html = page(client, shop)
    assert not any(word in html for word in ("Rejected one", "Withdrawn one", "Ended one"))
    assert public.listing(shop) == []


def test_nothing_shows_while_the_switch_is_off(
    client, shop, make_pledge, staff_member, monkeypatch
):
    make_pledge("approved", staff=staff_member)
    monkeypatch.setattr(config, "enabled", lambda: False)
    assert public.listing(shop) == []
    assert "A free shirt" not in page(client, shop)


def test_an_other_audience_is_worded_as_set(client, shop, make_pledge, staff_member):
    make_pledge("approved", staff=staff_member, audience="level_exact", level=3)
    assert "For members at level 3<" in page(client, shop).replace("\n", "<")
