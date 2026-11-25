"""Shared fixtures for the crews tests (slice SO1): each switch set on its own with the data file untouched, a clock pinned at midday that also moves the clock the day model imported by name, a third and a fourth person, a day with limited places and a crew of three."""

from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.crews import config, rules
from apps.events import models as day_models
from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the day tests)
    admin_user,
    coordinator,
    english,
    make_day,
    make_user,
    org,
    owner,
    second_volunteer,
    staff_user,
    volunteer,
)
from apps.hours.tests.conftest import at_midday  # noqa: F401  (the clock stands at 12:00 UTC on 2026-10-20)

NOW = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


class Clock:
    """The one clock of a test: `advance(hours=24)` moves Django's `timezone.now` and the day model's own `now` together."""

    def __init__(self, monkeypatch):
        self.now = NOW
        monkeypatch.setattr(timezone, "now", lambda: self.now)
        monkeypatch.setattr(day_models, "now", lambda: self.now)

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture
def clock(at_midday, monkeypatch):  # noqa: F811  (the imported fixture is the argument)
    return Clock(monkeypatch)


@pytest.fixture
def crews_on(monkeypatch):
    monkeypatch.setattr(config, "crews_enabled", lambda: True)


@pytest.fixture
def buddy_on(monkeypatch):
    monkeypatch.setattr(config, "buddy_enabled", lambda: True)


@pytest.fixture
def both_on(crews_on, buddy_on):
    """Both switches on."""


@pytest.fixture
def third(db, django_user_model):
    return make_user(django_user_model, "xena")


@pytest.fixture
def outsider(db, django_user_model):
    """Somebody who is in no crew and holds no place."""
    return make_user(django_user_model, "oscar")


@pytest.fixture
def day(org, clock):  # noqa: F811
    """An open day three days from the pinned clock with five places."""
    return make_day(org, capacity=5, title="Pantry shift")


@pytest.fixture
def crew(crews_on, volunteer, second_volunteer, third):  # noqa: F811
    """Vera's crew of three: Vera (the leader), Walt and Xena."""
    made = rules.create(volunteer, "Saturday pals")
    rules.join(second_volunteer, made.invite_token)
    rules.join(third, made.invite_token)
    return made
