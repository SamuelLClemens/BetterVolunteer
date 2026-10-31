"""Shared fixtures for community tests: synthetic people at example.com (Vera, Walt and Stan) who worked volunteer days, with hours written straight to the table (hours rules are tested in apps/hours)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.hours.models import HourEntry
from apps.hours.tests.conftest import (  # noqa: F401  (fixtures shared with the hours, event and organization tests)
    admin_user,
    coordinator,
    english,
    make_day,
    org,
    other_org,
    owner,
    rival,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.social import services


def past_day(organization, days=10, **fields):
    """A volunteer day that has already happened."""
    return make_day(organization, starts_at=timezone.now() - timedelta(days=days), **fields)


def worked(user, day, status="verified"):
    """`user` worked this day for two hours; verified and declined entries carry a decision time."""
    return HourEntry.objects.create(
        user=user,
        org=day.org,
        event=day,
        worked_on=day.starts_at.date(),
        minutes=120,
        status=status,
        decided_at=timezone.now() if status in ("verified", "declined") else None,
    )


def opt_in(*users):
    for user in users:
        services.set_discoverable(user, True)


def code_of(user):
    return services.preference_for(user).code


@pytest.fixture
def shared_day(request):
    """A day Vera and Walt both worked and had verified, ten days ago."""
    day = past_day(request.getfixturevalue("org"))
    worked(request.getfixturevalue("volunteer"), day)
    worked(request.getfixturevalue("second_volunteer"), day)
    return day
