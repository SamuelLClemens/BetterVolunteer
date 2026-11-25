"""Shared fixtures for ratings tests: synthetic people at example.com, volunteers whose hours a coordinator verified, and for RT1 the switch, made-up wording, and a way to write and age a record."""

import copy
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the organization and hours tests)
    admin_user,
    coordinator,
    english,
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
from apps.hours import services as hours
from apps.hours.tests.conftest import log_hours, member_of
from apps.ratings import config
from apps.ratings.models import VolunteerRecord

MARK = "Zebra"  # every category and reason says this in the tests that look for leaks
SENTENCE = (
    "Zebra answer: the bus changed its route"  # a volunteer's answer, found by a plain search
)
GOOD = {  # six of the ten categories: the least a rating needs
    "reliability": 5,
    "punctuality": 4,
    "directions": 5,
    "effort": 4,
    "quality": 5,
    "teamwork": 4,
}


def verified(person, organization, by, minutes=60):
    """Hours the person gave, verified by `by` (a team member of the organization). Another length makes another entry."""
    entry = log_hours(person, organization, minutes=minutes)
    hours.decide(member_of(organization, by), entry, "verified")
    return entry


@pytest.fixture
def served(request):
    """Vera, with an hour at City Shelter that Cora verified."""
    get = request.getfixturevalue
    return verified(get("volunteer"), get("org"), get("coordinator"))


def many_volunteers(django_user_model, organization, by, count):
    """`count` more volunteers, each with an hour that `by` verified."""
    people = []
    for number in range(count):
        person = django_user_model.objects.create_user(
            f"guest{number}@example.com", display_name=f"Guest {number}"
        )
        verified(person, organization, by)
        people.append(person)
    return people


@pytest.fixture
def rt_on(monkeypatch):
    """The RT1 switch on for one test (data/ratings.json keeps it off)."""
    monkeypatch.setattr(config, "volunteer_ratings_enabled", lambda: True)


@pytest.fixture
def zebra(monkeypatch):
    """Every category and reason made to say Zebra, so a plain search for the word finds any leak of what a record says."""
    data = copy.deepcopy(config._data())
    for row in data["categories"]:
        row["name"], row["about"]["label"] = f"{MARK} {row['key']}", f"{MARK} meaning"
    for row in data["flag_reasons"]:
        row["name"] = f"{MARK} {row['key']}"
    monkeypatch.setattr(config, "_data", lambda: data)


def make_record(organization, volunteer_, author, kind="flag", reason="lateness", **fields):
    """A record written straight to the table (the rules have their own tests)."""
    flag = kind == "flag"
    return VolunteerRecord.objects.create(
        org=organization,
        volunteer=volunteer_,
        author=author,
        author_role="owner",
        kind=kind,
        reason=reason if flag else "",
        scores={} if flag else dict(GOOD),
        **fields,
    )


def age(record, **delta):
    """Move a record's day of posting back in time (it is stamped when saved)."""
    when = timezone.now() - timedelta(**delta)
    VolunteerRecord.objects.filter(pk=record.pk).update(created_at=when)
    record.refresh_from_db()
