"""Shared fixtures for rewards tests: synthetic people at example.com, verified hours written straight to the table (hours rules are tested in apps/hours) and an approved business that has taken the pledge."""

from decimal import Decimal

import pytest

from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the organization and event tests)
    admin_user,
    coordinator,
    english,
    org,
    other_org,
    owner,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.levels import services as levels
from apps.levels.tests.conftest import give_hours
from apps.rewards import pledges
from apps.sponsors.tests.conftest import (  # noqa: F401  (a business with an owner, an admin and a staff member)
    pending_shop,
    shop,
    shop_owner,
)

PIN = {"latitude": Decimal("30.267200"), "longitude": Decimal("-97.743100")}


@pytest.fixture
def member_with(request, client):
    """Sign in Vera with this many verified hours; returns her."""
    vera, nonprofit = request.getfixturevalue("volunteer"), request.getfixturevalue("org")

    def sign_in(hours, status="verified"):
        if hours:
            give_hours(vera, nonprofit, hours, status=status)
        client.force_login(vera)
        return vera

    return sign_in


@pytest.fixture
def pledged(request):
    """Corner Shop (approved; Bea owns it, Adam is admin, Sam is staff) with a live pledge."""
    business, boss = request.getfixturevalue("shop"), request.getfixturevalue("shop_owner")
    pledges.take(boss, business, category="grocery", address="1 Main Street, Austin", **PIN)
    return business


@pytest.fixture
def active_member(request):
    """Vera with 8 verified hours inside the last 365 days: Active."""
    vera = request.getfixturevalue("volunteer")
    give_hours(vera, request.getfixturevalue("org"), 8)
    return vera


def link_for(user, now=None):
    """The signed token of the user's card, as a business gets it from the card page."""
    return levels.make_token(levels.card_for(user), now)
