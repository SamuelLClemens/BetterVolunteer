"""Badge tiers (BZ1; item 166): the rules are the DRAFT numbers of data/business_page.json, only a live pledge has a tier, the switch is the only way a tier shows, and the cost does not grow with the number of businesses."""

from datetime import date

from apps.rewards import pledges
from apps.rewards.tests.conftest import PIN

from .. import tiers
from .conftest import age


def test_no_tier_shows_while_the_switch_is_off(pledged):
    assert tiers.of(pledged) is None and tiers.of_many([pledged]) == {}


def test_a_new_live_pledge_is_a_supporter(pledged, page_switch):
    page_switch(tiers_enabled=True)
    tier = tiers.of(pledged)
    assert (tier.id, tier.rank, tier.label) == ("supporter", 1, "Supporter")


def test_a_business_without_a_pledge_or_with_an_ended_one_has_no_tier(
    shop, shop_owner, page_switch
):
    page_switch(tiers_enabled=True)
    assert tiers.of(shop) is None
    pledges.take(shop_owner, shop, category="grocery", address="1 Main Street", **PIN)
    assert tiers.of(shop).id == "supporter"
    pledges.end(shop_owner, shop)
    assert tiers.of(shop) is None


def test_partner_needs_three_months_and_ten_different_members(pledged, page_switch, used_by):
    page_switch(tiers_enabled=True)
    age(pledged, 95)  # at least three whole months in any calendar
    used_by(pledged, 9)
    assert tiers.of(pledged).id == "supporter"  # one member short
    used_by(pledged, 1)
    assert tiers.of(pledged).id == "partner"
    age(pledged, 80)  # always under three months
    assert tiers.of(pledged).id == "supporter"  # the members are not enough alone


def test_one_member_using_the_discount_often_counts_once(pledged, page_switch, used_by):
    page_switch(tiers_enabled=True)
    age(pledged, 95)
    used_by(pledged, 9, uses=3)  # 27 uses, 9 people
    assert tiers.of(pledged).id == "supporter"


def test_uses_by_deleted_accounts_count_for_nobody(pledged, page_switch, used_by):
    page_switch(tiers_enabled=True)
    age(pledged, 95)
    used_by(pledged, 9, anonymous=5)
    assert tiers.of(pledged).id == "supporter"


def test_champion_needs_a_year_thirty_members_and_an_approved_offer(
    pledged, page_switch, used_by, make_offer
):
    page_switch(tiers_enabled=True)
    age(pledged, 370)  # at least twelve whole months
    used_by(pledged, 30)
    assert tiers.of(pledged).id == "partner"  # no offer yet
    make_offer(state="pending")
    assert tiers.of(pledged).id == "partner"  # only an approved offer counts
    make_offer()
    assert tiers.of(pledged).id == "champion"
    age(pledged, 350)  # always under twelve months
    assert tiers.of(pledged).id == "partner"


def test_a_tier_is_never_stored(pledged, page_switch):
    page_switch(tiers_enabled=True)
    assert not hasattr(pledged.pledge, "tier") and "tier" not in {
        field.name for field in type(pledged.pledge)._meta.get_fields()
    }


def test_the_cost_does_not_grow_with_the_number_of_businesses(
    pledged, second_shop, shop_owner, page_switch, django_assert_max_num_queries
):
    page_switch(tiers_enabled=True)
    pledges.take(shop_owner, second_shop, category="grocery", address="2 Main Street", **PIN)
    with django_assert_max_num_queries(3):
        found = tiers.of_many([pledged, second_shop])
    assert set(found) == {pledged.pk, second_shop.pk}


def test_whole_months_between_two_days():
    start = date(2026, 1, 15)
    assert tiers.months_between(start, date(2026, 4, 15)) == 3
    assert tiers.months_between(start, date(2026, 4, 14)) == 2
    assert tiers.months_between(date(2025, 11, 25), date(2026, 11, 25)) == 12
    assert tiers.months_between(date(2026, 1, 31), date(2026, 2, 28)) == 0
    assert tiers.months_between(date(2026, 5, 1), date(2026, 1, 1)) == 0  # never under 0
