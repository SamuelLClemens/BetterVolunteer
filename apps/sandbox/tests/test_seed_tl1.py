"""The TL1 seed (talent search): Sam is open to both sides with the parts docs/TESTING.md promises, Maya is not, the seed is safe to run twice, and it adds no hour."""

import pytest
from django.contrib.auth import get_user_model

from apps.hours.models import HourEntry
from apps.sandbox.people import BY_KEY
from apps.sandbox.seeds import s82_talent
from apps.talent.models import Openness

pytestmark = pytest.mark.django_db


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def test_sam_is_open_to_both_sides_and_maya_is_not(seeded):
    row = Openness.objects.get(user=person("seasoned"))
    assert row.open_to_work and row.open_to_nonprofits and row.show_name and row.share_area
    assert row.employer_parts == ["hours", "endorsements", "recognition"]
    assert not Openness.objects.filter(user=person("maya")).exists()


def test_the_seed_runs_twice_and_adds_no_hour(seeded):
    hours, ref = HourEntry.objects.count(), Openness.objects.get(user=person("seasoned")).ref
    s82_talent.talent()
    assert HourEntry.objects.count() == hours
    assert Openness.objects.filter(user=person("seasoned")).count() == 1
    assert Openness.objects.get(user=person("seasoned")).ref == ref
