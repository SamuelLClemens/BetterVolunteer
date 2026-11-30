"""The pledge rules (BZ4): who may make one, what it may state, the audience and level rule, the staff decision, the log, and that a change to an approved pledge goes back to staff."""

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from apps.giving import services
from apps.giving.models import GivingPledge

pytestmark = pytest.mark.django_db
SHIRT = {"kind": "item", "title": "A free shirt", "terms": "One per member.", "units": 40}


def test_the_owner_and_an_admin_make_a_pledge_and_the_rest_do_not(
    shop, shop_owner, admin_user, stranger, org, staff_user
):
    pledge = services.create(shop_owner, shop, **SHIRT)
    assert (pledge.state, pledge.country, pledge.audience, pledge.level) == (
        "draft",
        "US",
        "all",
        0,
    )
    assert [line.kind for line in pledge.lines.all()] == ["created"]
    for outsider in (stranger, staff_user):
        with pytest.raises(PermissionDenied):
            services.create(outsider, shop, **SHIRT)
    with pytest.raises(PermissionDenied):
        services.create(shop_owner, org, **SHIRT)  # a nonprofit gives no pledges


def test_a_business_that_is_not_approved_makes_no_pledge(pending_shop):
    with pytest.raises(PermissionDenied):
        services.create(pending_shop.memberships.get().user, pending_shop, **SHIRT)


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"kind": "cash"}, "kind"),
        ({"kind": "item", "units": 0}, "units"),
        ({"units": 501}, "units"),
        ({"total_minor": 100}, "total_minor"),
        (
            {"kind": "gift_card", "units": None, "face_value_minor": 2500, "total_minor": 1000},
            "total_minor",
        ),
        (
            {"kind": "gift_card", "units": None, "face_value_minor": 1, "total_minor": 501},
            "total_minor",
        ),
        (
            {"kind": "gift_card", "units": None, "face_value_minor": None, "total_minor": 1000},
            "face_value_minor",
        ),
        ({"kind": "donation", "units": None}, "total_minor"),
        ({"kind": "donation", "units": 5, "total_minor": 1000}, "total_minor"),
        ({"audience": "level_exact", "level": 0}, "level"),
        ({"audience": "level_up", "level": 21}, "level"),
        ({"audience": "named"}, "audience"),
        ({"metro": "tlv"}, "metro"),
        ({"title": " "}, "terms"),
        ({"terms": "We give $20 per hour you volunteer."}, "terms"),
        ({"terms": "Paid for each volunteer hour."}, "terms"),
        ({"title": "Earn 5 points"}, "terms"),
    ],
)
def test_what_a_pledge_may_not_state_is_refused_next_to_its_field(shop, shop_owner, fields, field):
    with pytest.raises(ValidationError) as caught:
        services.create(shop_owner, shop, **{**SHIRT, **fields})
    assert field in caught.value.message_dict
    assert not GivingPledge.objects.exists()


def test_each_kind_is_stored_as_stated(shop, shop_owner):
    card = services.create(
        shop_owner,
        shop,
        kind="gift_card",
        title="Gift cards",
        terms="t",
        face_value_minor=2500,
        total_minor=50000,
    )
    assert (card.units, card.currency) == (20, "USD")  # worked out, never typed
    gift = services.create(
        shop_owner, shop, kind="discount_total", title="Discounts", terms="t", total_minor=100000
    )
    assert (gift.units, gift.currency) == (None, "USD")
    gave = services.create(
        shop_owner,
        shop,
        kind="donation",
        title="Running costs",
        terms="t",
        total_minor=20000,
        audience="level_exact",
        level=2,
    )
    assert (gave.audience, gave.level) == ("level_exact", 2)
    assert services.create(shop_owner, shop, **SHIRT).currency == ""


def test_the_number_of_open_pledges_is_capped(shop, shop_owner, giving_on):
    giving_on(max_open_pledges=2)
    first = services.create(shop_owner, shop, **SHIRT)
    services.create(shop_owner, shop, **SHIRT)
    with pytest.raises(ValidationError):
        services.create(shop_owner, shop, **SHIRT)
    services.withdraw(shop_owner, first)  # a withdrawn pledge no longer counts
    services.create(shop_owner, shop, **SHIRT)


def test_staff_approve_or_reject_a_pending_pledge_and_the_log_keeps_each_step(
    make_pledge, staff_member, shop_owner
):
    pledge = make_pledge("pending")
    with pytest.raises(PermissionDenied):
        services.approve(shop_owner, pledge)  # the business never approves its own words
    with pytest.raises(ValidationError):
        services.reject(staff_member, pledge, " ")
    services.reject(staff_member, pledge, "Say what size range.")
    assert (pledge.state, pledge.state_note, pledge.reviewed_by) == (
        "rejected",
        "Say what size range.",
        staff_member,
    )
    services.submit(shop_owner, pledge)  # fixed and sent again
    services.approve(staff_member, pledge)
    assert [line.kind for line in pledge.lines.all()] == [
        "created",
        "submitted",
        "rejected",
        "submitted",
        "approved",
    ]
    with pytest.raises(ValidationError):
        services.approve(staff_member, pledge)  # only a waiting pledge is decided


def test_a_draft_cannot_be_approved_without_being_sent(make_pledge, staff_member):
    with pytest.raises(ValidationError):
        services.approve(staff_member, make_pledge())


def test_changing_an_approved_pledge_sends_it_back_to_staff(make_pledge, staff_member, shop_owner):
    pledge = make_pledge("approved", staff=staff_member)
    services.change(shop_owner, pledge, units=400)
    pledge.refresh_from_db()
    assert (pledge.state, pledge.units, pledge.reviewed_by) == ("pending", 400, None)
    assert pledge.lines.last().kind == "changed"
    with pytest.raises(ValidationError):
        services.change(shop_owner, pledge, terms="Cash for each hour")  # still screened


def test_a_withdrawn_pledge_stays_withdrawn_and_cannot_be_changed(
    make_pledge, shop_owner, stranger
):
    pledge = make_pledge()
    with pytest.raises(PermissionDenied):
        services.withdraw(stranger, pledge)
    services.withdraw(shop_owner, pledge)
    services.withdraw(shop_owner, pledge)
    assert pledge.lines.filter(kind="withdrawn").count() == 1
    with pytest.raises(ValidationError):
        services.change(shop_owner, pledge, units=3)


def test_a_business_that_loses_approval_cannot_have_a_pledge_approved(
    make_pledge, staff_member, shop
):
    pledge = make_pledge("pending")
    shop.status = "pending"
    shop.save()
    with pytest.raises(ValidationError):
        services.approve(staff_member, pledge)
