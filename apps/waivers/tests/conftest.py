"""Shared fixtures for the waiver tests (slice C14): the switch on, an organization with a day, and one published version."""

import pytest

from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the day tests)
    admin_user,
    coordinator,
    english,
    make_day,
    org,
    other_org,
    owner,
    rival,
    staff_user,
    volunteer,
)
from apps.waivers import config, rules


@pytest.fixture
def waivers_on(monkeypatch):
    monkeypatch.setattr(config, "enabled", lambda: True)


@pytest.fixture
def waiver_day(org, owner, waivers_on):  # noqa: F811  (the imported fixtures are the arguments)
    """A day that requires the organization's first waiver."""
    day = make_day(org)
    rules.publish("owner", org, owner, "Volunteer waiver", "I take part at my own risk.")
    rules.set_required("owner", owner, day, True)
    return day
