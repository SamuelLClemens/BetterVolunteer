"""Shared fixtures for profile tests: synthetic people at example.com (Vera volunteers, Walt and Rita are other members) and verified hours written straight to the table (hours rules are tested in apps/hours)."""

import pytest

from apps.audience.tests.conftest import world  # noqa: F401  (the owner Iris and the eight viewers of PV1)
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


def share(scene, audience):
    """Iris's whole profile for one audience of PV1: C10's choice for Only me and Public, every section for the two in between (lists: Family)."""
    from apps.audience.models import CHOSEN, PUBLIC  # noqa: PLC0415
    from apps.profiles import sections  # noqa: PLC0415

    for key in sections.KEYS:
        sections.set_section(scene.owner, key, None)
    services.set_visibility(scene.owner, "public" if audience == PUBLIC else "private")
    if audience not in ("only_me", PUBLIC):
        lists = [scene.family.pk] if audience == CHOSEN else []
        for key in sections.KEYS:
            sections.set_section(scene.owner, key, audience, lists)
    return services.profile_for(scene.owner)


@pytest.fixture
def impact_switch(monkeypatch):
    """Set the IM1 switches and numbers for one test (`impact_switch(views_enabled=True)`); the data file stays untouched."""
    from apps.profiles import impactconfig  # noqa: PLC0415

    def set_to(**changes):
        monkeypatch.setattr(impactconfig, "_data", lambda: {**impactconfig.DEFAULTS, **changes})

    return set_to


@pytest.fixture
def share_switch(monkeypatch):
    """Set the C10b switches, rates and LinkedIn words for one test (`share_switch(value_enabled=True)`); the data file stays untouched."""
    from apps.profiles import shareconfig  # noqa: PLC0415

    def set_to(**changes):
        monkeypatch.setattr(shareconfig, "_data", lambda: {**shareconfig.DEFAULTS, **changes})

    return set_to
