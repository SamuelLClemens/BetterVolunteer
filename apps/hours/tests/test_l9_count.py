"""L9: the staff count of joined members with a verified hour reads only hours the team verified, never a pending entry."""

import pytest
from django.utils import timezone

from apps.levels.tests.conftest import give_hours
from apps.waitlist import services
from apps.waitlist.models import Entry


@pytest.mark.django_db
def test_joined_members_are_counted_once_they_have_a_verified_hour(volunteer, org):
    Entry.objects.create(
        email=volunteer.email,
        door="member",
        country="US",
        language="en",
        consent_version="1",
        consent_at=timezone.now(),
        joined_at=timezone.now(),
        user=volunteer,
    )
    assert services.counts()["joined_verified"] == 0
    give_hours(volunteer, org, 1, status="pending")
    assert services.counts()["joined_verified"] == 0
    give_hours(volunteer, org, 2)
    assert services.counts()["joined_verified"] == 1
