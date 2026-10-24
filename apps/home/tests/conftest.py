"""Shared fixtures for member home tests: synthetic people at example.com, volunteer days running now and later, and verified hours."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.models import SignUp
from apps.hours.tests.conftest import (  # noqa: F401  (fixtures shared with the hours, event and organization tests)
    admin_user,
    coordinator,
    english,
    make_day,
    member_of,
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
from apps.levels.tests.conftest import give_hours  # noqa: F401  (verified hours written straight to the table)


def join(user, day):
    SignUp.objects.create(event=day, user=user)
    return day


def running_day(organization, user, **fields):
    """A three-hour day that began two hours ago, joined by `user`: check-in is open."""
    start = timezone.now() - timedelta(hours=2)
    return join(
        user, make_day(organization, starts_at=start, ends_at=start + timedelta(hours=3), **fields)
    )


def later_day(organization, user, days=3, **fields):
    """A day some days from now, joined by `user`."""
    start = timezone.now() + timedelta(days=days)
    return join(user, make_day(organization, starts_at=start, **fields))


@pytest.fixture
def member(request):
    """Vera: a brand-new member with no hours and nothing joined."""
    return request.getfixturevalue("volunteer")
