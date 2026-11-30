"""Fixtures for the proposal tests: the switch on, an Active adult volunteer, a listed business and a proposal's form data. Check-in helpers and the nonprofit with its team come from the check-in fixtures."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.checkin.tests.conftest import (  # noqa: F401  (fixtures shared with the check-in tests)
    INSIDE,
    admin_user,
    agreed,
    arrive,
    coordinator,
    english,
    leave,
    make_day,
    member_of,
    org,
    other_org,
    owner,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.levels.tests.conftest import give_hours
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS
from apps.proposals import config, services


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setattr(config, "enabled", lambda: True)


@pytest.fixture
def adult(volunteer, org):  # noqa: F811
    """Vera: 18 or older, with 10 verified hours (Active needs 8 in a year)."""
    volunteer.adult_confirmed_at = timezone.now()
    volunteer.save()
    give_hours(volunteer, org, 10)
    return volunteer


@pytest.fixture
def business(stranger):  # noqa: F811
    shop = orgs.register(stranger, {**DETAILS, "name": "Corner Shop", "kind": "business"})
    orgs.review(shop, "approved", None)
    stranger.adult_confirmed_at = timezone.now()
    stranger.save()
    return shop


def data(**changes):
    """The day a proposal asks for, a week from now, in Austin."""
    start = timezone.now() + timedelta(days=7)
    base = {
        "title": "Park clean-up",
        "description": "Bring gloves.",
        "starts_at": start,
        "ends_at": start + timedelta(hours=3),
        "timezone": "America/Chicago",
        "venue_name": "Zilker Park",
        "address": "2100 Barton Springs Rd",
        "city": "Austin",
        "place_country": "US",
        "latitude": Decimal("30.267200"),
        "longitude": Decimal("-97.743100"),
        "radius_m": 150,
        "capacity": None,
    }
    return {**base, **changes}


def propose(user, host, **changes):
    return services.submit(user, host, data(**changes), "Vera Test")


def accepted(user, host, mine):
    """A proposal the host accepted: the ordinary day it became."""
    return services.decide(mine, propose(user, host), True).event


@pytest.fixture
def volunteer_two(second_volunteer):  # noqa: F811
    """Walt: an adult who is not the proposer."""
    second_volunteer.adult_confirmed_at = timezone.now()
    second_volunteer.save()
    return second_volunteer
