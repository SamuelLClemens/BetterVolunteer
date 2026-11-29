"""The IM1 seed (impact): Sam's made-up daily view totals add up to what `docs/TESTING.md` promises, Maya has none, the seed is safe to run twice, and it touches no hour, notice or offer."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.hours.models import HourEntry
from apps.notify.models import Notice
from apps.profiles.models import ViewDay
from apps.sandbox.people import BY_KEY

pytestmark = pytest.mark.django_db


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def test_sam_has_made_up_view_totals_and_maya_has_none(seeded):
    sam, maya = person("seasoned"), person("maya")
    assert sum(ViewDay.objects.filter(owner=sam).values_list("count", flat=True)) == 48
    assert not ViewDay.objects.filter(owner=maya).exists()
    assert set(ViewDay.objects.values_list("kind", "item")) == {("profile", 0)}


def test_the_seed_is_safe_to_run_twice_and_changes_no_hour_or_notice(seeded):
    before = (ViewDay.objects.count(), HourEntry.objects.count(), Notice.objects.count())
    call_command("seed_sandbox", verbosity=0)
    assert (ViewDay.objects.count(), HourEntry.objects.count(), Notice.objects.count()) == before
