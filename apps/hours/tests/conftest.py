"""Shared fixtures for hours tests: synthetic people at example.com, a volunteer day that took place and an entry factory."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.models import SignUp
from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the organization and event tests)
    admin_user,
    coordinator,
    english,
    make_day,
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
from apps.hours import services
from apps.orgs.models import Membership


def yesterday():
    return timezone.now().date() - timedelta(days=1)


def log_hours(user, organization, **fields):
    """Hours logged through the rules: yesterday, one hour, unless the fields say otherwise."""
    data = {"worked_on": yesterday(), "minutes": 60, "description": "Packed boxes", "event": None}
    data.update(fields)
    return services.log(
        user, organization, data["worked_on"], data["minutes"], data["description"], data["event"]
    )


def member_of(organization, user):
    """The person's membership: the actor the rules take when someone decides hours."""
    return Membership.objects.get(org=organization, user=user)


@pytest.fixture
def held_day(request):
    """A three-hour volunteer day that began yesterday, with the volunteer signed up."""
    start = timezone.now() - timedelta(days=1)
    day = make_day(
        request.getfixturevalue("org"), starts_at=start, ends_at=start + timedelta(hours=3)
    )
    SignUp.objects.create(event=day, user=request.getfixturevalue("volunteer"))
    return day
