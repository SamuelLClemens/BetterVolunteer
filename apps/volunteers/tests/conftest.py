"""Fixtures for the volunteer list and waiting list tests: an approved nonprofit with its team (from the events and orgs fixtures), synthetic volunteers at example.com, and helpers that make past days and say who came to them."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.checkin.models import CheckIn
from apps.events.models import SignUp
from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the events tests)
    admin_user,
    coordinator,
    english,
    make_day,
    make_user,
    org,
    other_org,
    owner,
    pending_org,
    rival,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.volunteers import config


def past_day(organization, days_ago=5, **fields):
    """A day that ended `days_ago` days ago."""
    start = timezone.now() - timedelta(days=days_ago)
    return make_day(organization, starts_at=start, ends_at=start + timedelta(hours=3), **fields)


def sign_up(user, event, came=False, role=None):
    """A sign-up (for a role, if given), and when `came` a verified check-in for it."""
    row = SignUp.objects.create(user=user, event=event, role=role)
    if came:
        CheckIn.objects.create(
            event=event,
            user=user,
            checked_in_at=event.starts_at,
            checked_out_at=event.ends_at,
            in_method="qr",
            outcome="verified",
        )
    return row


def team_url(name, organization, **kwargs):
    return reverse(f"volunteers:{name}", kwargs={"org": organization.slug, **kwargs})


def with_settings(monkeypatch, **changes):
    """The numbers and switches of data/volunteers.json with these values changed."""
    real = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(real, **changes))


@pytest.fixture
def notes_on(monkeypatch):
    with_settings(monkeypatch, notes_enabled=True)
