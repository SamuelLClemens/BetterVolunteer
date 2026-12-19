"""BV2-7: the location retention purge clears old settled results and nothing else."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.checkin import purge
from apps.checkin.models import CheckIn
from apps.checkin.policy import policy
from apps.checkin.tests.conftest import arrive, leave, running_day_for

KEEP = timedelta(days=365)


def settled(user, org, ended_days_ago, outcome="verified"):
    day = running_day_for(org, user, hours_ago=3)
    arrive(user, day)
    leave(user, day)
    row = CheckIn.objects.get(event=day, user=user)
    ended = timezone.now() - timedelta(days=ended_days_ago)
    CheckIn.objects.filter(pk=row.pk).update(
        checked_out_at=ended, outcome=outcome, in_distance_m=7, out_distance_m=9, readings_inside=3
    )
    return row.pk


@pytest.mark.django_db
def test_the_shipped_number_is_a_period_in_days():
    assert policy().retention >= timedelta(days=1)


@pytest.mark.django_db
def test_an_old_settled_check_in_loses_its_location_results_and_keeps_the_rest(org, volunteer):
    pk = settled(volunteer, org, ended_days_ago=400)
    assert purge.purge(keep=KEEP) == 1
    row = CheckIn.objects.get(pk=pk)
    assert row.in_inside is None and row.in_distance_m is None and row.in_accuracy_m is None
    assert row.out_inside is None and row.out_distance_m is None and row.out_accuracy_m is None
    assert (row.readings_inside, row.readings_outside, row.readings_none) == (0, 0, 0)
    assert row.last_inside_at is None
    assert row.outcome == "verified" and row.checked_out_at is not None and row.in_method
    assert purge.purge(keep=KEEP) == 0  # a second run finds nothing


@pytest.mark.django_db
def test_a_recent_check_in_is_left_alone(org, volunteer):
    pk = settled(volunteer, org, ended_days_ago=30)
    assert purge.purge(keep=KEEP) == 0
    assert CheckIn.objects.get(pk=pk).in_distance_m == 7


@pytest.mark.django_db
def test_a_check_in_waiting_for_the_team_is_never_cleared(org, volunteer):
    pk = settled(volunteer, org, ended_days_ago=900, outcome="review")
    assert purge.purge(keep=KEEP) == 0
    assert CheckIn.objects.get(pk=pk).in_distance_m == 7


@pytest.mark.django_db
def test_the_command_runs_and_reports(org, volunteer):
    settled(volunteer, org, ended_days_ago=10_000)
    out = StringIO()
    call_command("purge_checkin_locations", stdout=out)
    assert "1 check-ins had their location results cleared" in out.getvalue()
