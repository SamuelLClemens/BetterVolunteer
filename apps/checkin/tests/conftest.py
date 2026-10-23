"""Shared fixtures for check-in tests: synthetic people at example.com, a volunteer day that is running now, and positions inside and outside its geofence."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.checkin import services
from apps.checkin.forms import Reading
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

INSIDE = Reading(
    30.26725, -97.7431, 12
)  # about 6 m from the venue pin (30.2672, -97.7431); the radius is 150 m
OUTSIDE = Reading(30.3000, -97.7431, 12)  # about 3.6 km north
VAGUE = Reading(30.26725, -97.7431, 900)  # the phone itself says it could be 900 m off
TEL_AVIV = {"latitude": Decimal("32.085300"), "longitude": Decimal("34.781800")}


def running_day_for(organization, user, hours_ago=2, **fields):
    """A three-hour day that began `hours_ago` hours ago, with `user` signed up."""
    start = timezone.now() - timedelta(hours=hours_ago)
    day = make_day(organization, starts_at=start, ends_at=start + timedelta(hours=3), **fields)
    SignUp.objects.create(event=day, user=user)
    return day


@pytest.fixture
def running_day(request):
    return running_day_for(request.getfixturevalue("org"), request.getfixturevalue("volunteer"))


def arrive(user, day, reading=INSIDE, token="", minutes=5):
    """Check in `minutes` after the day began."""
    return services.check_in(
        user, day, reading, token, now=day.starts_at + timedelta(minutes=minutes)
    )


def leave(user, day, reading=INSIDE, token="", minutes=120, **kwargs):
    """Check out `minutes` after the day began (two hours: 115 credited after `arrive`)."""
    return services.check_out(
        user, day, reading, token, now=day.starts_at + timedelta(minutes=minutes), **kwargs
    )
