"""Shared fixtures for rewards tests: synthetic people at example.com and verified hours written straight to the table (hours rules are tested in apps/hours)."""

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
from apps.levels.tests.conftest import give_hours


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
