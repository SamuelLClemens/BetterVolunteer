"""Shared fixtures for levels tests: synthetic people at example.com and verified hours written straight to the table (hours rules are tested in apps/hours)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the organization and event tests)
    admin_user,
    coordinator,
    english,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
    volunteer,
)
from apps.hours.models import HourEntry


def give_hours(user, organization, hours, status="verified", auto_rule="", first_day=1):
    """Entries of up to 12 hours on separate days, the first `first_day` days ago and each later one a day earlier, `status` as given (verified ones carry a decision time; `auto_rule` marks a check-in rule as the verifier)."""
    left, day = int(hours * 60), first_day
    while left > 0:
        minutes = min(left, 12 * 60)
        HourEntry.objects.create(
            user=user,
            org=organization,
            worked_on=timezone.now().date() - timedelta(days=day),
            minutes=minutes,
            status=status,
            auto_rule=auto_rule,
            decided_at=timezone.now() if status in ("verified", "declined") else None,
        )
        left, day = left - minutes, day + 1


@pytest.fixture
def climber(request):
    """Vera: 72 verified hours, which is level 4, Blueberry, on the draft ladder."""
    user = request.getfixturevalue("volunteer")
    give_hours(user, request.getfixturevalue("org"), 72)
    return user
