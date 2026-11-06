"""Shared fixtures for core tests: an approved nonprofit, a member and a pledged business, which the launch gates and the error pages are proved against."""

from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the event tests)
    admin_user,
    coordinator,
    english,
    org,
    owner,
    pending_org,
    staff_user,
    stranger,
    volunteer,
)
from apps.rewards.tests.conftest import pledged, shop, shop_owner  # noqa: F401
