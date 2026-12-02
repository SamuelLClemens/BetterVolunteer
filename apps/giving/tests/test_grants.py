"""Free items and services for members at a level (BZ5): approval makes one open offer, a member claims once and picks a size, the rule shows its reason, sizes and stock never go below zero, the ledger stays clean, and every page answers 404 while the switch is off."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.benefits import ledger
from apps.benefits.models import Offer, Reservation
from apps.benefits.tests.conftest import engine_on, members, staff_member, switch  # noqa: F401
from apps.giving import config, grant, services
from apps.giving.tests.conftest import giving_on, make_pledge  # noqa: F401
from apps.levels.tests.conftest import give_hours

pytestmark = pytest.mark.django_db


@pytest.fixture
def grants_on(giving_on, engine_on):  # noqa: F811
    giving_on(grants_enabled=True)


def approved(make_pledge, staff_member, **fields):  # noqa: F811
    return make_pledge("approved", staff=staff_member, **fields)


def test_approval_makes_one_open_offer(grants_on, make_pledge, staff_member):  # noqa: F811
    pledge = approved(make_pledge, staff_member)
    offer = pledge.offer
    assert offer.claim_mode == "open" and offer.state == "approved"
    assert offer.units == 40 and offer.pool == 40 and offer.value_per_unit == 0
    assert offer.per_member_limit == 1 and offer.min_level == 1 and offer.level_rule == "up"
    assert Offer.objects.count() == 1


def test_no_offer_while_the_switch_is_off(giving_on, engine_on, make_pledge, staff_member):  # noqa: F811
    pledge = approved(make_pledge, staff_member)
    assert pledge.offer_id is None and Offer.objects.count() == 0


def test_a_gift_card_makes_no_offer(grants_on, make_pledge, staff_member):  # noqa: F811
    pledge = make_pledge("pending")
    pledge.kind = "gift_card"  # in memory only: the rule reads the kind
    assert grant.make_offer(pledge, staff_member) is None
    assert Offer.objects.count() == 0


def test_member_claims_once_with_a_size(grants_on, make_pledge, staff_member, members):  # noqa: F811
    pledge = approved(make_pledge, staff_member, options=[("S", 10), ("M", 30)])
    (member,) = members(1)
    unit, why = grant.claim(member, pledge.offer, "M")
    assert why == "" and unit.option_label == "M"
    again, why = grant.claim(member, pledge.offer, "S")
    assert again is None and why
    assert dict(grant.sizes_left(pledge.offer)) == {"S": 10, "M": 29}
    assert not ledger.audit()


def test_a_size_must_be_picked_and_a_gone_size_is_refused(
    grants_on,
    make_pledge,
    staff_member,
    members,  # noqa: F811
):
    pledge = approved(make_pledge, staff_member, units=2, options=[("S", 1), ("M", 1)])
    first, second, third = members(3)
    assert grant.claim(first, pledge.offer, "")[1] == "pick_size"
    assert grant.claim(first, pledge.offer, "S")[0] is not None
    assert grant.claim(second, pledge.offer, "S")[1] == "size_gone"
    assert grant.claim(second, pledge.offer, "M")[0] is not None
    assert grant.claim(third, pledge.offer, "M")[0] is None


def test_exact_level_loses_the_claim_after_moving_past(
    grants_on,
    make_pledge,
    staff_member,
    members,
    org,  # noqa: F811
):
    pledge = approved(make_pledge, staff_member, audience="level_exact", level=1)
    (member,) = members(1)
    unit, _ = grant.claim(member, pledge.offer)
    assert unit is not None
    give_hours(member, org, 200)
    other, why = grant.claim(member, pledge.offer)
    assert other is None
    assert Reservation.objects.filter(member=member, offer=pledge.offer).count() == 1


def test_a_member_below_the_level_is_refused(grants_on, make_pledge, staff_member, members):  # noqa: F811
    pledge = approved(make_pledge, staff_member, level=5)
    (member,) = members(1)
    unit, why = grant.claim(member, pledge.offer)
    assert unit is None and why


def test_changing_the_number_after_approval_is_refused(
    grants_on,
    make_pledge,
    staff_member,
    shop_owner,  # noqa: F811
):
    pledge = approved(make_pledge, staff_member)
    with pytest.raises(ValidationError):
        services.change(shop_owner, pledge, units=10)


def test_changing_the_words_pauses_the_offer(grants_on, make_pledge, staff_member, shop_owner):  # noqa: F811
    pledge = approved(make_pledge, staff_member)
    services.change(shop_owner, pledge, title="A free hat")
    pledge.offer.refresh_from_db()
    assert pledge.offer.state == "pending"


def test_withdrawing_ends_the_offer(grants_on, make_pledge, staff_member, shop_owner):  # noqa: F811
    pledge = approved(make_pledge, staff_member)
    services.withdraw(shop_owner, pledge)
    pledge.offer.refresh_from_db()
    assert pledge.offer.state == "withdrawn"


def test_the_claimed_count_hides_a_small_number(grants_on, make_pledge, staff_member, members):  # noqa: F811
    pledge = approved(make_pledge, staff_member)
    (member,) = members(1)
    grant.claim(member, pledge.offer)
    cell = grant.claimed_cell(pledge)
    assert cell.state == "hidden"


def test_the_list_page_and_claim_post(grants_on, make_pledge, staff_member, members, client):  # noqa: F811
    pledge = approved(make_pledge, staff_member, options=[("S", 40)])
    (member,) = members(1)
    client.force_login(member)
    page = client.get(reverse("giving:grants"))
    assert page.status_code == 200 and b"A free shirt" in page.content
    sent = client.post(reverse("giving:grant_claim", args=[pledge.offer_id]), {"option": "S"})
    assert sent.status_code == 302
    page = client.get(reverse("giving:grants"))
    assert b"You claimed this" in page.content


def test_the_pages_answer_404_while_off(giving_on, engine_on, members, client):  # noqa: F811
    (member,) = members(1)
    client.force_login(member)
    assert client.get(reverse("giving:grants")).status_code == 404
    assert client.post(reverse("giving:grant_claim", args=[1])).status_code == 404
    assert config.grants_enabled() is False
