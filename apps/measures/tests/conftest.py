"""Shared fixtures for the staff measures tests: the page switched on or off, the owner's launch metros, staff and members at example.com, approved nonprofits and pledged businesses in both countries, and verified hours written straight to the table (the rules of hours are tested in apps/hours)."""

import itertools
from dataclasses import replace
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone, translation

from apps.hours.models import HourAudit, HourEntry
from apps.measures import config
from apps.orgs import services as orgs
from apps.orgs import supply
from apps.rewards.models import Pledge

LAUNCH = {
    "US": ("nyc", "bos"),
    "IL": ("tlv", "jer"),
}  # the owner's confirmed metros (data/supply.json)
_OWNERS = itertools.count()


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
    """The switch OFF, whatever the shipped file says."""
    shipped = replace(config.settings(), enabled=False)
    monkeypatch.setattr(config, "settings", lambda: shipped)


@pytest.fixture
def launch(monkeypatch):
    """The owner's four launch metros, whatever the shipped file holds today."""
    confirmed = replace(supply.settings(), launch_metros=LAUNCH)
    monkeypatch.setattr(supply, "settings", lambda: confirmed)
    return LAUNCH


@pytest.fixture
def staff(client, django_user_model):
    user = django_user_model.objects.create_user("staff@example.com", is_staff=True)
    client.force_login(user)
    return user


@pytest.fixture
def member(client, django_user_model):
    user = django_user_model.objects.create_user("member@example.com")
    client.force_login(user)
    return user


@pytest.fixture
def owner(db, django_user_model):
    return django_user_model.objects.create_user("owner@example.com", display_name="Olive")


def make_org(owner, name, city, country="US", status="approved", kind="nonprofit"):
    """An organisation of `owner`, or of a new person when `owner` is None (one person may run five)."""
    if owner is None:
        owner = get_user_model().objects.create_user(f"owner{next(_OWNERS)}@example.com")
    org = orgs.register(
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
        orgs.review(org, status, None)
    return org


def give(user, org, minutes, worked_on, status="verified", auto_rule="", event=None, **extra):
    """One hours entry; a verified or declined one carries a decision time (a database rule), and `extra` sets fields such as created_at."""
    entry = HourEntry.objects.create(
        user=user,
        org=org,
        event=event,
        worked_on=worked_on,
        minutes=minutes,
        status=status,
        auto_rule=auto_rule,
        decided_at=timezone.now() if status in ("verified", "declined") else None,
    )
    if extra:
        HourEntry.objects.filter(pk=entry.pk).update(**extra)
    return entry


def flag(entry):
    """A check-in rule flagged the entry for review (as C7 writes it)."""
    HourAudit.objects.create(entry=entry, action="flagged")


def pledge(org, category="food"):
    return Pledge.objects.create(
        org=org,
        category=category,
        address="1 Main Street",
        latitude="40.712800",
        longitude="-74.006000",
        discount_percent=5,
    )


def days_ago(n):
    return timezone.localdate() - timedelta(days=n)
