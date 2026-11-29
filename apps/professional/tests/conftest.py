"""Shared fixtures for the professional side's tests: the PV1 world (Iris owns the parts; the eight viewers), the held switches turned on one at a time, and verified hours, an accepted endorsement and recommendations written straight to the table. Synthetic people at example.com only."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.models import EventCause, Role, RoleSkill, SignUp
from apps.events.tests.conftest import make_day
from apps.hours.models import HourEntry
from apps.professional import config
from apps.profiles.tests.conftest import (  # noqa: F401  (the PV1 world, the organizations and the people shared with the profile tests)
    admin_user,
    coordinator,
    english,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
    volunteer,
    walt,
    world,
)
from apps.ratings.models import Endorsement

ALL_OFF = {"view_enabled": False, "recommendations_enabled": False, "record_link_enabled": False}


@pytest.fixture
def switches(monkeypatch):
    """Set the DRAFT values of data/professional.json for one test: switches(record_link_enabled=True). The held switches stay off unless named."""

    def setter(**changes):
        monkeypatch.setattr(config, "_data", lambda: {**config.DEFAULTS, **ALL_OFF, **changes})

    setter()
    return setter


@pytest.fixture
def all_on(switches):
    switches(view_enabled=True, recommendations_enabled=True, record_link_enabled=True)


def verified_day(nonprofit, user, *, minutes=120, days_ago=1, skill=None, causes=(), title="Shift"):
    """A volunteer day with a verified hour on it; `skill` makes the user's role ask for it, `causes` tag the day."""
    day = make_day(nonprofit, title=title)
    for cause in causes:
        EventCause.objects.create(event=day, cause=cause)
    role = None
    if skill:
        role = Role.objects.create(event=day, name="Helper")
        RoleSkill.objects.create(role=role, skill=skill)
    SignUp.objects.create(event=day, user=user, role=role)
    return HourEntry.objects.create(
        user=user,
        org=nonprofit,
        event=day,
        worked_on=timezone.now().date() - timedelta(days=days_ago),
        minutes=minutes,
        status="verified",
        decided_at=timezone.now(),
    )


def endorsement(nonprofit, endorser, member, *, status="accepted", words="", skills=("teamwork",)):
    return Endorsement.objects.create(
        org=nonprofit,
        volunteer=member,
        endorser=endorser,
        endorser_role="coordinator",
        skills=list(skills),
        recommendation=words,
        status=status,
        decided_at=None if status == "pending" else timezone.now(),
    )
