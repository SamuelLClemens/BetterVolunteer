"""Sponsorship rules: plan_for, who may choose (anonymous, nonprofit owner, business owner, another business's owner, staff, admin), a plan that does not exist, changing plans with an audit line, and the viewer kinds."""

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.orgs import services as orgs
from apps.sponsors import services
from apps.sponsors.models import SponsorshipChange, SponsorshipChoice

pytestmark = pytest.mark.django_db


def test_plan_for_is_none_without_a_choice_or_an_organization(shop):
    assert services.plan_for(shop) is None
    assert services.plan_for(None) is None


def test_plan_for_returns_a_small_dict_that_also_reads_as_attributes(shop, shop_owner):
    services.choose(shop_owner, shop, "pro")
    plan = services.plan_for(shop)
    assert plan == {"key": "pro", "name": "Pro", "colour": "green", "stars": 3}
    assert isinstance(plan, dict)
    assert plan.name == "Pro" and plan["stars"] == 3  # the business dashboard reads .name
    with pytest.raises(AttributeError):
        plan.price  # noqa: B018  (only the four keys exist)


def test_plan_for_costs_one_query(shop, shop_owner, django_assert_num_queries):
    services.choose(shop_owner, shop, "basic")
    with django_assert_num_queries(1):
        services.plan_for(shop)


def test_a_key_no_longer_in_the_file_shows_no_plan(shop):
    SponsorshipChoice.objects.create(org=shop, plan="gold")
    assert services.plan_for(shop) is None


def test_the_owner_of_a_business_may_choose(shop, shop_owner):
    assert services.may_choose(shop_owner, shop)


def test_a_business_that_waits_for_approval_may_choose_but_a_closed_one_may_not(pending_shop):
    owner = pending_shop.memberships.get().user
    assert services.may_choose(owner, pending_shop)
    for status in ("rejected", "closed"):
        orgs.review(pending_shop, status, None)
        assert not services.may_choose(owner, pending_shop)


@pytest.mark.parametrize("who", ["admin_user", "staff_user", "coordinator", "stranger", "owner"])
def test_nobody_but_the_business_owner_may_choose(request, shop, who):
    assert not services.may_choose(request.getfixturevalue(who), shop)


def test_a_visitor_may_not_choose(shop):
    assert not services.may_choose(AnonymousUser(), shop)


def test_a_nonprofit_owner_may_not_choose_for_their_nonprofit(org, owner):
    assert not services.may_choose(owner, org)  # plans are for businesses
    with pytest.raises(orgs.RuleError):
        services.choose(owner, org, "pro")
    assert not SponsorshipChoice.objects.exists()


def test_another_businesss_owner_cannot_choose_for_this_one(shop, other_org, stranger):
    assert services.may_choose(stranger, other_org)  # their own, yes
    with pytest.raises(orgs.RuleError):
        services.choose(stranger, shop, "ultimate")
    assert services.plan_for(shop) is None


@pytest.mark.parametrize("who", ["admin_user", "staff_user"])
def test_a_team_member_who_is_not_the_owner_is_refused(request, shop, who):
    with pytest.raises(orgs.RuleError):
        services.choose(request.getfixturevalue(who), shop, "basic")
    assert not SponsorshipChoice.objects.exists() and not SponsorshipChange.objects.exists()


@pytest.mark.parametrize("key", ["gold", "", "PRO", "pro "])
def test_a_plan_that_does_not_exist_is_refused(shop, shop_owner, key):
    with pytest.raises(orgs.RuleError):
        services.choose(shop_owner, shop, key)
    assert not SponsorshipChoice.objects.exists() and not SponsorshipChange.objects.exists()


def test_choosing_creates_the_choice_and_one_audit_line(shop, shop_owner):
    assert services.choose(shop_owner, shop, "pro") is True
    choice = SponsorshipChoice.objects.get(org=shop)
    assert (choice.plan, choice.chosen_by) == ("pro", shop_owner)
    line = SponsorshipChange.objects.get()
    assert (line.org, line.from_plan, line.to_plan, line.changed_by) == (
        shop,
        "",
        "pro",
        shop_owner,
    )


def test_changing_plans_keeps_every_step_and_the_same_one_changes_nothing(shop, shop_owner):
    services.choose(shop_owner, shop, "basic")
    services.choose(shop_owner, shop, "ultimate")
    assert services.choose(shop_owner, shop, "ultimate") is False  # no new line
    assert SponsorshipChoice.objects.count() == 1  # one row per business
    assert services.plan_for(shop).key == "ultimate"
    steps = [(c.from_plan, c.to_plan) for c in SponsorshipChange.objects.order_by("id")]
    assert steps == [("", "basic"), ("basic", "ultimate")]


def test_changing_from_a_key_that_left_the_file_records_it(shop, shop_owner):
    SponsorshipChoice.objects.create(org=shop, plan="gold")
    services.choose(shop_owner, shop, "starter")
    line = SponsorshipChange.objects.get()
    assert (line.from_plan, line.to_plan) == ("gold", "starter")


def test_deleting_the_person_keeps_the_audit_line(shop, shop_owner):
    services.choose(shop_owner, shop, "basic")
    shop_owner.delete()  # the business passes on or closes; the trail stays, without a name
    line = SponsorshipChange.objects.get()
    assert line.changed_by is None and line.to_plan == "basic"


def test_viewer_kinds(shop, shop_owner, admin_user, staff_user, org, owner, stranger, pending_shop):
    assert services.viewer(AnonymousUser()).kind == "visitor"
    assert services.viewer(owner).kind == "no_business"  # owns only a nonprofit
    assert services.viewer(shop_owner).kind == "owner"
    assert services.viewer(staff_user).kind == "team"
    assert services.viewer(admin_user).kind == "team"
    seen = services.viewer(shop_owner)
    assert seen.org == shop and seen.may_choose and seen.current is None
    assert not services.viewer(staff_user).may_choose
    services.choose(shop_owner, shop, "pro")
    assert services.viewer(staff_user).current.key == "pro"  # the team reads the plan


def test_an_owner_of_several_businesses_picks_one_by_slug(shop, second_shop, shop_owner):
    first = services.viewer(shop_owner)
    assert first.org == shop and set(first.businesses) == {shop, second_shop}
    assert services.viewer(shop_owner, second_shop.slug).org == second_shop
    assert services.viewer(shop_owner, "no-such-business").org == shop


def test_a_slug_of_someone_elses_business_is_ignored(shop, shop_owner, other_org):
    assert services.viewer(shop_owner, other_org.slug).org == shop
