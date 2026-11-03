"""Shared fixtures for notice tests: synthetic people at example.com, hours decided by a coordinator, and the founder's draft ceiling swapped for a small one."""

import pytest

from apps.hours import services
from apps.hours.tests.conftest import (  # noqa: F401  (fixtures shared with the hours, event and organization tests)
    admin_user,
    claim_for,
    coordinator,
    english,
    log_hours,
    member_of,
    org,
    other_org,
    owner,
    pending_org,
    second_volunteer,
    staff_user,
    stranger,
    us_registry,
    volunteer,
)
from apps.notify import mail
from apps.notify.limits import Limits


@pytest.fixture
def decide(request, django_capture_on_commit_callbacks):
    """Decide hours as the coordinator and let the email step run, as it does once a real request commits."""
    team = member_of(request.getfixturevalue("org"), request.getfixturevalue("coordinator"))

    def run(entry, verdict="verified", note=""):
        with django_capture_on_commit_callbacks(execute=True):
            return services.decide(team, entry, verdict, note)

    return run


@pytest.fixture
def ceiling(monkeypatch):
    """Set the day's ceiling for notice emails."""

    def set_to(number):
        monkeypatch.setattr(mail, "limits", lambda: Limits(number, 100, 50))

    return set_to
