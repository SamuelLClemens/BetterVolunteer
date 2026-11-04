"""Shared fixtures for profile tests: synthetic people at example.com (Vera volunteers, Walt and Rita are other members) and verified hours written straight to the table (hours rules are tested in apps/hours)."""

import pytest

from apps.levels.tests.conftest import (  # noqa: F401  (fixtures and helper shared with the levels tests)
    admin_user,
    climber,
    coordinator,
    english,
    give_hours,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
    volunteer,
)
from apps.media.tests.conftest import settle  # noqa: F401  (runs what a commit triggers: a removed image's file is deleted then)
from apps.orgs.tests.conftest import make_user
from apps.profiles import services


@pytest.fixture
def walt(db, django_user_model):
    return make_user(django_user_model, "walt")


@pytest.fixture
def public_vera(request):
    """Vera's profile, made public by her."""
    vera = request.getfixturevalue("volunteer")
    services.set_visibility(vera, "public")
    return services.profile_for(vera)
