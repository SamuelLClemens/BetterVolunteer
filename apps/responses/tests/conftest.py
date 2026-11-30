"""Fixtures for the response tests: the nonprofit, its team and synthetic volunteers come from the events and volunteers fixtures."""

from dataclasses import replace
from datetime import timedelta

from django.utils import timezone

from apps.responses import config
from apps.responses.models import Intake
from apps.volunteers.tests.conftest import (  # noqa: F401  (fixtures shared with the volunteer tests)
    admin_user,
    coordinator,
    english,
    make_day,
    make_user,
    org,
    other_org,
    owner,
    rival,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)


def with_settings(monkeypatch, **changes):
    """The numbers and switches of data/responses.json with these values changed."""
    real = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(real, **changes))


def answered_in(org, event, users, hours, response="seen"):  # noqa: F811
    """One answered request per person, each waiting this many hours (real rows with real timestamps)."""
    asked = timezone.now() - timedelta(days=5)
    for user, wait in zip(users, hours, strict=True):
        Intake.objects.create(
            org=org,
            event=event,
            user=user,
            kind="signup",
            created_at=asked,
            response=response,
            responded_at=asked + timedelta(hours=wait),
        )
