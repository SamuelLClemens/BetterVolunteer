"""Shared fixtures for the journal tests (JR1): each switch set on its own with the data file untouched, two members who each worked a verified day at one nonprofit, a connection between them, and a way to upload a photo that carries a camera name and a position."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.audience.tests.conftest import connect  # noqa: F401  (two members connected, written straight to the table)
from apps.events.models import EventCause
from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the day tests)
    admin_user,
    coordinator,
    english,
    make_day,
    make_user,
    org,
    other_org,
    owner,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.hours.models import HourEntry
from apps.media.tests import images
from apps.media.tests.conftest import file_exists, settle, storage  # noqa: F401  (the image helpers)
from apps.memories import config
from apps.quests import minors


def _on(monkeypatch, *names):
    for name in names:
        monkeypatch.setattr(config, name, lambda: True)


@pytest.fixture
def journal_on(monkeypatch):
    _on(monkeypatch, "journal_enabled")


@pytest.fixture
def photos_on(monkeypatch, journal_on):
    _on(monkeypatch, "photos_enabled")


@pytest.fixture
def sharing_on(monkeypatch, journal_on):
    _on(monkeypatch, "sharing_enabled")


@pytest.fixture
def year_on(monkeypatch, journal_on):
    _on(monkeypatch, "year_ago_enabled")


@pytest.fixture
def all_on(journal_on, photos_on, sharing_on, year_on):
    """Every switch on."""


@pytest.fixture
def minor(monkeypatch):
    """Make a member under 18 by name: `minor("vera@example.com")`; nobody is one by default (no age is stored yet)."""
    names = set()
    monkeypatch.setattr(minors, "is_minor", lambda user: user.email in names)
    return names.add


def worked(user, day):
    """Verified hours for the member on the day."""
    return HourEntry.objects.create(
        user=user,
        org=day.org,
        event=day,
        worked_on=day.starts_at.date(),
        minutes=120,
        status="verified",
        decided_at=timezone.now(),
    )


@pytest.fixture
def day(org):  # noqa: F811  (the imported fixture is the argument)
    return make_day(org, title="Pantry shift")


@pytest.fixture
def vera_day(volunteer, day):  # noqa: F811  (the imported fixtures are the arguments)
    """Vera worked a day with verified hours."""
    worked(volunteer, day)
    return day


@pytest.fixture
def no_photos_day(org):  # noqa: F811  (the imported fixture is the argument)
    """A day that serves housing, which is on the draft list of days that refuse photos."""
    found = make_day(org, title="Shelter night")
    EventCause.objects.create(event=found, cause="housing")
    return found


def photo(**options):
    """An upload that carries a camera name and a position, to prove neither is kept."""
    return SimpleUploadedFile("me.jpg", images.jpeg(exif=images.exif_with_gps()), "image/jpeg")
