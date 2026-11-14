"""Fixtures for job tests: approved nonprofits in both countries, a team and the switch turned on or off."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.utils import timezone, translation

from apps.jobs import config
from apps.jobs.models import JobOpening
from apps.orgs import services
from apps.orgs.models import Membership


@pytest.fixture(autouse=True)
def english():
    translation.activate("en")
    yield
    translation.deactivate()


@pytest.fixture
def on(monkeypatch):
    """The switch ON, whatever the shipped file says."""
    shipped = replace(config.settings(), enabled=True)
    monkeypatch.setattr(config, "settings", lambda: shipped)


@pytest.fixture
def off(monkeypatch):
    """The switch OFF, whatever the shipped file says (the file has been ON since J2)."""
    shipped = replace(config.settings(), enabled=False)
    monkeypatch.setattr(config, "settings", lambda: shipped)


@pytest.fixture
def users(db, django_user_model):
    make = django_user_model.objects.create_user
    return {
        "owner": make("olive@example.com", display_name="Olive"),
        "coord": make("carl@example.com", display_name="Carl"),
        "viewer": make("vera@example.com", display_name="Vera"),
        "stranger": make("sam@example.com", display_name="Sam"),
    }


def make_org(owner, name, city, country="US", status="approved", kind="nonprofit"):
    org = services.register(
        owner,
        {
            "kind": kind,
            "name": name,
            "summary": "",
            "description": "",
            "country": country,
            "city": city,
            "website": "",
        },
    )
    if status != "pending":
        services.review(org, status, None)
    return org


@pytest.fixture
def org(users):
    made = make_org(users["owner"], "Austin Pantry", "Austin")
    Membership.objects.create(org=made, user=users["coord"], role="coordinator")
    Membership.objects.create(org=made, user=users["viewer"], role="viewer")
    return made


def make_job(org, title="Kitchen lead", **extra):
    fields = {
        "title": title,
        "summary": "Run the pantry kitchen.",
        "kind": "full_time",
        "city": org.city,
        "country": org.country,
        "apply_url": "https://pantry.example.org/jobs/1",
        "expires_on": timezone.localdate() + timedelta(days=30),
    }
    fields.update(extra)
    return JobOpening.objects.create(org=org, **fields)
