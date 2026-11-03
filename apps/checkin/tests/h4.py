"""Shared by the H4 tests of hours a clean check-in vouches for: a fixed evening, a held day (09:00 to 12:00 on its own clock) and the helpers that arrive, log and look."""

from datetime import UTC, datetime, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.checkin import watch
from apps.hours.models import HourEntry

from .conftest import INSIDE, arrive

NOW = datetime(
    2026, 10, 20, 20, 0, tzinfo=UTC
)  # the evening of a day that ran 09:00 to 12:00 on its own clock (06:00 to 09:00 UTC)


@pytest.fixture(autouse=True)
def evening(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)


def at(day, minutes):
    return day.starts_at + timedelta(minutes=minutes)


def missed(user, day, last=143, **kwargs):
    """Checked in at 09:07 on the day's clock, the page last read inside at 11:23, and nobody checked out."""
    mine = arrive(user, day, INSIDE, minutes=7)
    if last:
        watch.record(user, day, INSIDE, now=at(day, last))
    return mine


def log(client, day, start, end, org=None):
    data = {"worked_on": day.local_start.date().isoformat(), "start": start, "end": end}
    data |= {"org": org.pk} if org else {"day": day.pk}
    url = reverse("hours:new") + (f"?org={org.slug}" if org else "")
    return client.post(url, data)


def newest(user):
    return HourEntry.objects.filter(user=user).latest("id")
