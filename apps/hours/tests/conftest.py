"""Shared fixtures for hours tests: synthetic people at example.com, a volunteer day that took place and an entry factory."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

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
from apps.orgs.models import Membership, RegistryClaim
from apps.orgs.tests.conftest import (  # noqa: F401  (the synthetic registers for unclaimed pages)
    il_registry,
    us_registry,
)

FOOD_BANK = "990000001"  # "Example Food Bank Inc", Austin, TX (us_registry)


@pytest.fixture
def at_midday(monkeypatch):
    """The clock stands at 12:00 UTC on a fixed day. Tests about evenings that run past midnight on a nonprofit's own clock need it: on the real clock they fail in the hours after midnight UTC, when yesterday evening in New York or Jerusalem has not ended yet."""
    now = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: now)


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


def claim_for(organization, identifier=FOOD_BANK):
    """The organization registered with this register number: its page is then the nonprofit's own."""
    return RegistryClaim.objects.create(
        org=organization,
        country="US",
        identifier=identifier,
        state="matched",
        official_name="Example Food Bank Inc",
    )


@pytest.fixture
def morning_day(request):
    """A three-hour volunteer day that began yesterday at 09:07 on its own clock (a daytime window, so no clock change can fall inside it), with the volunteer signed up."""
    zone = ZoneInfo("Asia/Jerusalem")
    start = (timezone.now() - timedelta(days=1)).astimezone(zone)
    start = start.replace(hour=9, minute=7, second=0, microsecond=0)
    day = make_day(
        request.getfixturevalue("org"), starts_at=start, ends_at=start + timedelta(hours=3)
    )
    SignUp.objects.create(event=day, user=request.getfixturevalue("volunteer"))
    return day


@pytest.fixture
def held_day(request):
    """A three-hour volunteer day that began yesterday, with the volunteer signed up."""
    start = timezone.now() - timedelta(days=1)
    day = make_day(
        request.getfixturevalue("org"), starts_at=start, ends_at=start + timedelta(hours=3)
    )
    SignUp.objects.create(event=day, user=request.getfixturevalue("volunteer"))
    return day
