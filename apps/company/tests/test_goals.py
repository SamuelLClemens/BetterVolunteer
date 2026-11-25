"""Paid volunteer time and challenges: who may set them, what is refused, and that removing one touches only this business's row."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.company import goals
from apps.company.models import Challenge, Policy
from apps.orgs import services as orgs

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def start(user, business, **changes):
    values = {
        "name": "Spring giving",
        "goal_hours": "50",
        "starts_on": TODAY.isoformat(),
        "ends_on": (TODAY + timedelta(days=30)).isoformat(),
    } | changes
    return goals.add_challenge(
        user, business, values["name"], values["goal_hours"], values["starts_on"], values["ends_on"]
    )


def test_the_paid_hours_are_stated_changed_and_removed(shop, shop_owner):
    assert goals.time_off(shop) == 0
    assert goals.set_time_off(shop_owner, shop, "16") == 16
    assert goals.time_off(shop) == 16
    goals.set_time_off(shop_owner, shop, "8")
    assert Policy.objects.count() == 1 and goals.time_off(shop) == 8
    goals.set_time_off(shop_owner, shop, "0")
    assert goals.time_off(shop) == 0


@pytest.mark.parametrize("typed", ["-1", "81", "abc", "", "2.5"])
def test_a_wrong_number_of_paid_hours_is_refused(shop, shop_owner, typed):
    with pytest.raises(orgs.RuleError):
        goals.set_time_off(shop_owner, shop, typed)
    assert Policy.objects.count() == 0


def test_only_owners_and_admins_of_an_approved_business_set_anything(
    shop, admin_user, staff_user, stranger, org, owner
):
    goals.set_time_off(admin_user, shop, "4")
    for who, business in ((staff_user, shop), (stranger, shop), (owner, org)):
        with pytest.raises(orgs.RuleError):
            goals.set_time_off(who, business, "4")
        with pytest.raises(orgs.RuleError):
            start(who, business)
    assert Challenge.objects.count() == 0


def test_a_challenge_is_added_and_listed_with_its_days(shop, shop_owner):
    row = start(shop_owner, shop)
    assert (row.name, row.goal_hours, row.starts_on) == ("Spring giving", 50, TODAY)


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "ab"},
        {"name": "x" * 61},
        {"goal_hours": "0"},
        {"goal_hours": "many"},
        {"starts_on": "soon"},
        {"ends_on": "2000-01-01"},
        {"ends_on": "2100-01-01"},
    ],
)
def test_a_wrong_challenge_is_refused(shop, shop_owner, changes):
    with pytest.raises(orgs.RuleError):
        start(shop_owner, shop, **changes)
    assert Challenge.objects.count() == 0


def test_only_so_many_challenges_run_at_once(shop, shop_owner, company_switch):
    company_switch(live_challenges=2)
    start(shop_owner, shop, name="One")
    start(shop_owner, shop, name="Two")
    with pytest.raises(orgs.RuleError):
        start(shop_owner, shop, name="Three")
    Challenge.objects.filter(name="One").update(
        starts_on=TODAY - timedelta(days=9), ends_on=TODAY - timedelta(days=1)
    )  # one has ended
    start(shop_owner, shop, name="Three")


def test_removing_a_challenge_touches_only_this_businesss_row(shop, second_shop, shop_owner):
    mine, theirs = start(shop_owner, shop), start(shop_owner, second_shop)
    goals.remove_challenge(shop_owner, shop, theirs.pk)
    assert Challenge.objects.count() == 2
    goals.remove_challenge(shop_owner, shop, mine.pk)
    assert list(Challenge.objects.values_list("pk", flat=True)) == [theirs.pk]
