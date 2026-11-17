"""Shared fixtures for quests tests: synthetic people at example.com and hours written straight to the table with any status (hours rules are tested in apps/hours). The clock stands at noon UTC on a fixed day, so a month's last day or midnight never changes a result."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.events.models import EventCause
from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the organization and event tests)
    admin_user,
    coordinator,
    english,
    make_day,
    org,
    other_org,
    owner,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.hours.models import HourEntry
from apps.quests import config

NOW = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)  # a Tuesday
TODAY = NOW.date()


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)


@pytest.fixture
def set_quests(monkeypatch):
    """Change the quests settings for one test: `set_quests(share_enabled=True)`."""
    base = config.settings()

    def apply(**changes):
        monkeypatch.setattr(config, "settings", lambda: replace(base, **changes))

    return apply


def hour(
    user, organization, on, minutes=60, status="verified", event=None, source="manual", decided=NOW
):
    """One hour entry written straight to the table; verified and declined entries carry the decision time `decided`."""
    return HourEntry.objects.create(
        user=user,
        org=organization,
        worked_on=on,
        minutes=minutes,
        status=status,
        event=event,
        source=source,
        decided_at=decided if status in ("verified", "declined") else None,
    )


def day_of(organization, *causes):
    """A volunteer day that serves these causes."""
    event = make_day(organization)
    for cause in causes:
        EventCause.objects.create(event=event, cause=cause)
    return event


def ago(days):
    return TODAY - timedelta(days=days)
