"""A discount total (BZ7): the stated terms on the page, the team's "recorded so far" worked out from Scan amounts and shown only from 10 members, Open or Fully used for the public, and no figure while the switch is off."""

from dataclasses import replace
from itertools import count

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.giving import config, discount, services
from apps.rewards.models import Pledge, Redemption

pytestmark = pytest.mark.django_db
TOKENS = count(1)

TOTAL = {
    "kind": "discount_total",
    "title": "Member discounts",
    "terms": "Extra discounts for members. Made-up terms.",
    "total_minor": 500_000,
    "audience": "all",
    "level": 0,
}


@pytest.fixture
def discount_on(giving_on, monkeypatch):
    base = config.settings()
    monkeypatch.setattr(
        config,
        "settings",
        lambda: replace(base, pledges_enabled=True, discount_totals_enabled=True),
    )


@pytest.fixture
def scanned(shop):
    """The shop's G3 pledge, so scans can be recorded."""
    return Pledge.objects.create(
        org=shop,
        category="food",
        address="1 Main St",
        latitude=30,
        longitude=-97,
        discount_percent=5,
    )


def scan(pledge, user, cents, n=1, currency="USD"):
    for _ in range(n):
        Redemption.objects.create(
            pledge=pledge, user=user, token_issued=next(TOKENS), purchase_cents=cents,
            currency=currency, discount_percent=5,
        )  # fmt: skip


def approved(make_pledge, staff_member, **fields):
    return make_pledge("approved", staff=staff_member, **{**TOTAL, "units": None, **fields})


def test_the_terms_are_stated_and_optional(shop, shop_owner, giving_on):
    pledge = services.create(shop_owner, shop, **TOTAL, extra_percent=10, member_limit_minor=5000)
    assert (pledge.extra_percent, pledge.member_limit_minor) == (10, 5000)
    bare = services.create(shop_owner, shop, **TOTAL)
    assert (bare.extra_percent, bare.member_limit_minor) == (None, None)


@pytest.mark.parametrize(
    "fields",
    [{"extra_percent": 0}, {"extra_percent": 101}, {"member_limit_minor": 600_000}],
)
def test_a_bad_percent_or_limit_is_refused(shop, shop_owner, giving_on, fields):
    with pytest.raises(ValidationError):
        services.create(shop_owner, shop, **TOTAL, **fields)


def test_only_a_discount_total_has_them(shop, shop_owner, giving_on):
    with pytest.raises(ValidationError):
        services.create(
            shop_owner, shop, kind="item", title="Shirt", terms="t", units=5, extra_percent=10
        )


def test_the_recorded_figure_is_the_bills_times_the_extra_percent(
    shop, members, scanned, make_pledge, staff_member, discount_on
):
    pledge = approved(make_pledge, staff_member, extra_percent=10)
    for person in members(10):
        scan(scanned, person, 10_000)
    assert discount.recorded(pledge) == (10_000, 10)  # 10 bills of $100 at 10%
    view = discount.team_view(pledge)
    assert (view["recorded"].text, view["recorded"].state) == ("$100", "value")
    assert view["total"] == "$5,000" and view["cap_reached"] is False


def test_under_ten_members_the_team_sees_the_floor_not_a_figure(
    shop, members, scanned, make_pledge, staff_member, discount_on
):
    pledge = approved(make_pledge, staff_member, extra_percent=10)
    for person in members(9):
        scan(scanned, person, 10_000)
    cell = discount.team_view(pledge)["recorded"]
    assert cell.state == "hidden" and "100" not in str(cell.text)


def test_with_no_percent_nothing_is_recorded(
    shop, members, scanned, make_pledge, staff_member, discount_on
):
    pledge = approved(make_pledge, staff_member)
    scan(scanned, members(1)[0], 10_000)
    assert discount.team_view(pledge)["recorded"].state == "absent"
    assert discount.used_up(pledge) is False


def test_only_amounts_inside_the_dates_and_in_the_currency_count(
    shop, members, scanned, make_pledge, staff_member, discount_on
):
    pledge = approved(make_pledge, staff_member, extra_percent=10)
    person = members(1)[0]
    scan(scanned, person, 10_000, currency="ILS")  # another currency
    Redemption.objects.create(
        pledge=scanned, user=person, token_issued=next(TOKENS), discount_percent=5
    )  # a scan with no amount
    assert discount.recorded(pledge)[0] == 0
    scan(scanned, person, 20_000)
    assert discount.recorded(pledge)[0] == 2_000


def test_a_scan_after_the_last_day_is_left_out(
    shop, members, scanned, make_pledge, staff_member, discount_on
):
    pledge = approved(make_pledge, staff_member, extra_percent=10)
    scan(scanned, members(1)[0], 10_000)
    Redemption.objects.update(created_at=pledge.created_at.replace(year=2030))
    pledge.ends_on = pledge.created_at.date()
    assert discount.recorded(pledge)[0] == 0


def test_the_cap_asks_the_team_and_the_public_sees_fully_used(
    client, shop, members, scanned, make_pledge, staff_member, discount_on
):
    pledge = approved(make_pledge, staff_member, extra_percent=100, total_minor=40_000)
    assert "Open" in client.get(f"/en/o/{shop.slug}/").content.decode()
    for person in members(10):
        scan(scanned, person, 5_000)  # $500 of bills at 100%
    assert discount.team_view(pledge)["cap_reached"] is True
    html = client.get(f"/en/o/{shop.slug}/").content.decode()
    assert "Fully used" in html and "$500" not in html and "recorded so far" not in html.lower()


def test_the_public_page_prints_the_terms_and_no_figure(
    client, shop, make_pledge, staff_member, discount_on
):
    approved(make_pledge, staff_member, extra_percent=10, member_limit_minor=5_000)
    html = client.get(f"/en/o/{shop.slug}/").content.decode()
    for text in (
        "Up to $5,000 in member discounts",
        "10% beyond",
        "Up to $50 for one member",
        "Stated by the business",
    ):
        assert text in html


def test_the_team_page_says_recorded_so_far_and_asks_at_the_cap(
    client, shop_owner, shop, members, scanned, make_pledge, staff_member, discount_on
):
    approved(make_pledge, staff_member, extra_percent=100, total_minor=50_000)
    for person in members(10):
        scan(scanned, person, 5_000)
    client.force_login(shop_owner)
    html = client.get(reverse("giving:manage", kwargs={"org": shop.slug})).content.decode()
    assert "Recorded so far" in html and "keep giving members the base discount" in html


def test_while_the_switch_is_off_only_the_words_show(
    client, shop, make_pledge, staff_member, giving_on
):
    approved(make_pledge, staff_member, extra_percent=10)
    html = client.get(f"/en/o/{shop.slug}/").content.decode()
    assert "Member discounts" in html and "member discounts<" not in html
    assert "Fully used" not in html and "beyond the base" not in html
    assert config.settings().discount_totals_enabled is False
