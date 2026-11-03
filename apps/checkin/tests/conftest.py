"""Shared fixtures for check-in tests: synthetic people at example.com, a volunteer day that is running now, and positions inside and outside its geofence."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.checkin import consent, services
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

REAL_HAS = consent.has  # the consent tests (H4) put this back


@pytest.fixture(autouse=True)
def agreed(monkeypatch):
    """Most check-in tests are about what happens once people agreed to location checks: they all have. The consent tests switch this off."""
    monkeypatch.setattr(consent, "has", lambda user: True)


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


@pytest.fixture
def held(request):
    """A three-hour day that ran 09:00 to 12:00 on its own clock (06:00 to 09:00 UTC on 20 October 2026), with the volunteer signed up; the H4 tests of what a check-in vouches for set the clock to that evening."""
    start = datetime(2026, 10, 20, 6, 0, tzinfo=UTC)
    day = make_day(
        request.getfixturevalue("org"), starts_at=start, ends_at=start + timedelta(hours=3)
    )
    SignUp.objects.create(event=day, user=request.getfixturevalue("volunteer"))
    return day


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
