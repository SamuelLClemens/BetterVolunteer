"""Shared fixtures for sponsors tests: synthetic people at example.com, a business with an owner, an admin and a staff member, and a nonprofit and another business to prove the rules against."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.orgs import services as orgs
from apps.orgs.models import Membership
from apps.orgs.tests.conftest import (  # noqa: F401  (fixtures shared with the organization tests)
    DETAILS,
    admin_user,
    coordinator,
    english,
    make_user,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
)

BUSINESS = {**DETAILS, "kind": "business", "name": "Corner Shop"}


@pytest.fixture
def shop_owner(db, django_user_model):
    return make_user(django_user_model, "bea")


@pytest.fixture
def shop(request, shop_owner):
    """An approved business: Bea owns it, Adam is its admin, Sam is on its staff."""
    business = orgs.register(shop_owner, BUSINESS)
    for who, role in (("admin_user", "admin"), ("staff_user", "staff")):
        Membership.objects.create(org=business, user=request.getfixturevalue(who), role=role)
    orgs.review(business, "approved", None)
    return business


@pytest.fixture
def second_shop(shop_owner):
    """A second approved business owned by Bea, for an owner who runs several."""
    business = orgs.register(shop_owner, {**BUSINESS, "name": "Corner Bakery"})
    orgs.review(business, "approved", None)
    return business


@pytest.fixture
def pending_shop(db, django_user_model):
    """A business still waiting for approval; its owner may already pick a plan."""
    return orgs.register(make_user(django_user_model, "pia"), {**BUSINESS, "name": "New Deli"})


@pytest.fixture
def sponsored_switch(monkeypatch):
    """`sponsored_switch(ads_enabled=True, sponsored_days_enabled=True, ...)`: the revenue switches for one test (the rest off); the file stays untouched."""
    from apps.sponsors import config

    def set_to(**changes):
        monkeypatch.setattr(config, "switches", lambda: replace(config.Switches(), **changes))

    return set_to


@pytest.fixture
def both_on(sponsored_switch):
    """Sponsored days and quests on, with the Sponsored slots switch they also need."""
    sponsored_switch(ads_enabled=True, sponsored_days_enabled=True, sponsored_quests_enabled=True)


def sponsor(business, kind="day", target=None, **fields):
    """A live sponsored item written straight to the row: `target` is the day for a day, the quest id for a quest, the metro id for a goal."""
    from apps.sponsors.models import SponsoredItem

    today = timezone.localdate()
    values = {
        "business": business,
        "kind": kind,
        "starts_on": today - timedelta(days=1),
        "ends_on": today + timedelta(days=30),
        "host_agreed": True,
        "active": True,
        "event": target if kind == "day" else None,
        "quest": target if kind == "quest" else "",
        "metro": target if kind == "goal" else "",
    }
    return SponsoredItem.objects.create(**{**values, **fields})
