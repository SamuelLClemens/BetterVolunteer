"""A crew's level (slice SO1): it grows from the verified hours members worked together on the days the crew signed up for, and from nothing else."""

import pytest
from django.utils import timezone

from apps.crews import config, holds, level, rules, signup
from apps.crews.models import Hold
from apps.hours.models import HourEntry

from .conftest import make_day

pytestmark = pytest.mark.django_db


def put(user, org, event, minutes, status="verified"):
    """One hour entry of `user` for `event`."""
    return HourEntry.objects.create(
        user=user,
        org=org,
        event=event,
        worked_on=timezone.localdate(),
        minutes=minutes,
        status=status,
        decided_at=timezone.now() if status in ("verified", "declined") else None,
    )


@pytest.fixture
def together(crew, day, volunteer, second_volunteer):
    """Vera signed the crew up; Walt took his place; Xena never did."""
    signup.sign_up(volunteer, crew, day)
    holds.confirm(second_volunteer, day)
    return day


def test_a_new_crew_is_level_one_with_nothing_shared(crew):
    standing = level.standing(crew)
    assert (standing.level, standing.minutes, standing.next_level) == (1, 0, 2)
    assert standing.minutes_to_next == config.level_hours()[1] * 60


def test_only_verified_hours_count(together, crew, org, volunteer, second_volunteer, third):
    put(volunteer, org, together, 120)  # counts
    put(second_volunteer, org, together, 180, status="pending")  # not verified yet
    put(third, org, together, 60, status="declined")
    assert level.shared_minutes(crew) == 120


def test_only_members_who_took_a_place_on_the_day_count(
    together, crew, org, volunteer, third, outsider
):
    put(volunteer, org, together, 120)  # counts
    put(third, org, together, 60)  # Xena never took her place
    put(outsider, org, together, 60)  # not in the crew at all
    assert level.shared_minutes(crew) == 120


def test_only_hours_on_a_day_the_crew_signed_up_for_count(together, crew, org, volunteer):
    put(volunteer, org, together, 60)  # counts
    put(volunteer, org, make_day(org, capacity=5, title="Another day"), 60)  # not a crew day
    put(volunteer, org, None, 60)  # no day at all
    assert level.shared_minutes(crew) == 60


def test_the_level_rises_with_the_shared_hours(
    together, crew, org, volunteer, second_volunteer, monkeypatch
):
    monkeypatch.setattr(config, "level_hours", lambda: [0, 2, 5, 9])
    vera = put(volunteer, org, together, 119)
    walt = put(second_volunteer, org, together, 1)  # 120 minutes: exactly 2 hours
    assert (level.standing(crew).level, level.standing(crew).next_level) == (2, 3)
    HourEntry.objects.filter(pk=vera.pk).update(minutes=59)  # 60 minutes: below level 2
    assert level.standing(crew).level == 1
    HourEntry.objects.filter(pk=vera.pk).update(minutes=359)  # 360 minutes: 6 hours
    assert level.standing(crew).level == 3
    HourEntry.objects.filter(pk=vera.pk).update(minutes=539)  # 540 minutes: 9 hours, the top
    top = level.standing(crew)
    assert (top.level, top.next_level, top.minutes_to_next) == (4, None, 0)
    assert walt.minutes == 1


def test_a_member_who_leaves_keeps_what_they_added(together, crew, org, second_volunteer):
    put(second_volunteer, org, together, 90)
    rules.leave(second_volunteer, crew)
    assert level.shared_minutes(crew) == 90


def test_a_member_who_handed_the_place_back_adds_nothing(
    crew, day, org, volunteer, second_volunteer
):
    signup.sign_up(volunteer, crew, day)
    holds.release(second_volunteer, day)
    put(second_volunteer, org, day, 120)
    assert level.shared_minutes(crew) == 0
    assert Hold.objects.get(user=second_volunteer).state == "cancelled"
