"""Shared fixtures for ratings tests: synthetic people at example.com, and volunteers whose hours a coordinator verified."""

import pytest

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
