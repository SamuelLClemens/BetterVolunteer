"""Shared fixtures for sponsors tests: synthetic people at example.com, a business with an owner, an admin and a staff member, and a nonprofit and another business to prove the rules against."""

import pytest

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
