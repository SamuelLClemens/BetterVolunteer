"""Shared fixtures for volunteer day tests: synthetic people at example.com, nonprofits in each state and a day factory."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import (  # noqa: F401  (fixtures shared with the organization tests)
    DETAILS,
    admin_user,
    coordinator,
    english,
    make_user,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
)

FAR = datetime(2035, 5, 14, 7, 0, tzinfo=UTC)  # 10:00 in Jerusalem (UTC+3 in May)


def make_day(organization, **fields):
    """A volunteer day three days from now unless the fields say otherwise."""
    start = fields.pop("starts_at", timezone.now() + timedelta(days=3))
    defaults = {
        "org": organization,
        "title": "Pantry shift",
        "description": "Pack the weekly food boxes.",
        "starts_at": start,
        "ends_at": fields.pop("ends_at", start + timedelta(hours=3)),
        "timezone": "Asia/Jerusalem",
        "venue_name": "Community Hall",
        "address": "1 Main Street",
        "city": "Austin",
        "country": "US",
        "latitude": Decimal("30.267200"),
        "longitude": Decimal("-97.743100"),
    }
    return Event.objects.create(**{**defaults, **fields})


@pytest.fixture
def volunteer(db, django_user_model):
    return make_user(django_user_model, "vera")


@pytest.fixture
def second_volunteer(db, django_user_model):
    return make_user(django_user_model, "walt")


@pytest.fixture
def rival(db, django_user_model):
    """A second approved nonprofit, to prove one organization's people cannot touch another's days."""
    created = orgs.register(
        make_user(django_user_model, "rita"), {**DETAILS, "name": "Hill Pantry"}
    )
    orgs.review(created, "approved", None)
    return created


@pytest.fixture
def pending_org(db, django_user_model):
    return orgs.register(make_user(django_user_model, "penny"), {**DETAILS, "name": "New Shelter"})


@pytest.fixture
def day(request):
    return make_day(request.getfixturevalue("org"))


def detail_url(day):
    return reverse("events:detail", kwargs={"pk": day.pk})


def manage_url(name, organization, **kwargs):
    return reverse(f"events:{name}", kwargs={"org": organization.slug, **kwargs})


@pytest.fixture
def noon(monkeypatch):
    """The clock stands at noon UTC of the real day, the same date in Israel and in the United States: a test that reads "today" on the server's clock then agrees with a page that reads it on the country's own (`markets.today`), at whatever hour the suite runs."""
    now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: now)
