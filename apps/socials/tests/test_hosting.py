"""Hosting a social (SO3): a partner business proposes one for a day of a nonprofit in its country, the size and the words are limited, the nonprofit accepts first, and a past day can host a social that has not started."""

from datetime import timedelta

import pytest

from apps.events.tests.conftest import make_day
from apps.orgs.services import RuleError
from apps.socials import hosting
from apps.socials.models import Social

pytestmark = pytest.mark.django_db


def ask(business, day, boss, **fields):
    data = {
        "starts_at": day.ends_at + timedelta(hours=40),
        "place": "Corner Shop reading corner",
        "capacity": 10,
    }
    return hosting.create(boss, business, day.pk, **{**data, **fields})


def test_a_partner_proposes_a_social_for_a_past_day(socials_on, pledged, shop_owner, day):
    made = ask(pledged, day, shop_owner)
    assert made.state == "proposed" and made.event == day and made.capacity == 10


def test_a_partner_proposes_a_social_for_an_upcoming_day(
    socials_on, pledged, shop_owner, future_day
):
    made = ask(pledged, future_day, shop_owner, starts_at=future_day.ends_at + timedelta(hours=2))
    assert made.event == future_day


def test_an_admin_may_host_and_staff_may_not(socials_on, pledged, admin_user, staff_user, day):
    assert ask(pledged, day, admin_user).created_by == admin_user
    with pytest.raises(RuleError):
        ask(pledged, day, staff_user)


def test_a_business_without_the_pledge_cannot_host(socials_on, shop, shop_owner, day):
    with pytest.raises(RuleError):
        ask(shop, day, shop_owner)


def test_a_nonprofit_cannot_host(socials_on, org, owner, day):
    with pytest.raises(RuleError):
        ask(org, day, owner)


@pytest.mark.parametrize("hours", [-5, 100])
def test_the_start_must_be_after_the_day_and_inside_the_window(
    socials_on, pledged, shop_owner, day, hours
):
    with pytest.raises(RuleError):
        ask(pledged, day, shop_owner, starts_at=day.ends_at + timedelta(hours=hours))


@pytest.mark.parametrize("size", [3, 41])
def test_the_size_has_a_floor_and_a_cap(socials_on, pledged, shop_owner, day, size):
    with pytest.raises(RuleError):
        ask(pledged, day, shop_owner, capacity=size)


@pytest.mark.parametrize("size", [4, 40])
def test_the_edges_of_the_size_range_are_allowed(socials_on, pledged, shop_owner, day, size):
    assert ask(pledged, day, shop_owner, capacity=size).capacity == size


@pytest.mark.parametrize(
    "words", ["see https://shop.example", "mail me@example.com", "www.shop.test", "shop.com"]
)
def test_no_web_or_email_address_in_the_place(socials_on, pledged, shop_owner, day, words):
    with pytest.raises(RuleError):
        ask(pledged, day, shop_owner, place=words)


def test_the_same_business_cannot_host_twice_for_a_day(socials_on, pledged, shop_owner, day):
    ask(pledged, day, shop_owner)
    with pytest.raises(RuleError):
        ask(pledged, day, shop_owner)


def test_a_declined_social_can_be_proposed_again(socials_on, pledged, shop_owner, owner, org, day):
    first = ask(pledged, day, shop_owner)
    hosting.decide(owner, org, first.pk, accept=False)
    assert ask(pledged, day, shop_owner).state == "proposed"


def test_a_day_of_another_country_cannot_be_picked(socials_on, pledged, shop_owner, org, clock):
    abroad = make_day(org, country="IL", starts_at=clock.now + timedelta(days=2))
    with pytest.raises(RuleError):
        ask(pledged, abroad, shop_owner)


def test_an_offer_needs_its_switch(socials_on, pledged, shop_owner, day):
    with pytest.raises(RuleError):
        ask(pledged, day, shop_owner, perk="A free hot drink")


def test_an_offer_is_kept_once_its_switch_is_on(socials_on, sponsored_on, pledged, shop_owner, day):
    assert ask(pledged, day, shop_owner, perk="A free hot drink").perk == "A free hot drink"


def test_alcohol_needs_its_switch(socials_on, pledged, shop_owner, day):
    with pytest.raises(RuleError):
        ask(pledged, day, shop_owner, alcohol=True)


def test_alcohol_is_allowed_once_its_switch_is_on(socials_on, alcohol_on, pledged, shop_owner, day):
    assert ask(pledged, day, shop_owner, alcohol=True).alcohol


def test_the_nonprofit_accepts(socials_on, pledged, shop_owner, owner, org, day):
    made = ask(pledged, day, shop_owner)
    assert hosting.decide(owner, org, made.pk, accept=True).state == "accepted"


def test_only_the_days_own_nonprofit_decides(
    socials_on, pledged, shop_owner, other_org, stranger, day
):
    made = ask(pledged, day, shop_owner)
    with pytest.raises(RuleError):
        hosting.decide(stranger, other_org, made.pk, accept=True)
    assert Social.objects.get(pk=made.pk).state == "proposed"


def test_the_business_may_cancel(socials_on, pledged, shop_owner, day):
    made = ask(pledged, day, shop_owner)
    assert hosting.cancel(shop_owner, pledged, made.pk).state == "cancelled"


def test_staff_may_not_cancel(socials_on, pledged, shop_owner, staff_user, day):
    made = ask(pledged, day, shop_owner)
    with pytest.raises(RuleError):
        hosting.cancel(staff_user, pledged, made.pk)
