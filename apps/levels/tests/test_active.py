"""Active membership (G2): 8 verified hours inside the last 365 days. Older hours, waiting, declined and noted hours do not count; the level still counts all verified hours and neither is stored."""

from datetime import timedelta

from django.utils import timezone

from apps.hours.models import HourEntry, SelfReportedHours
from apps.levels import services
from apps.levels.models import Card

from .conftest import give_hours

EIGHT = 8 * 60


def log(user, org, minutes, days_ago, status="verified"):
    """One entry of exact minutes, worked this many days ago."""
    return HourEntry.objects.create(
        user=user,
        org=org,
        worked_on=timezone.localdate() - timedelta(days=days_ago),
        minutes=minutes,
        status=status,
        decided_at=timezone.now() if status in ("verified", "declined") else None,
    )


def test_a_new_member_is_not_active_and_has_eight_hours_to_go(volunteer):
    member = services.membership(volunteer)
    assert not member.active and member.recent_minutes == 0 and member.minutes_to_active == EIGHT
    assert (member.hours_needed, member.window_days) == (8, 365)


def test_eight_verified_hours_inside_the_window_make_a_member_active(volunteer, org):
    log(volunteer, org, EIGHT - 1, days_ago=10)
    short = services.membership(volunteer)
    assert not short.active and short.minutes_to_active == 1  # a minute short
    log(volunteer, org, 1, days_ago=11)
    member = services.membership(volunteer)
    assert member.active and member.minutes_to_active == 0


def test_hours_older_than_the_window_do_not_count_but_the_level_keeps_them(volunteer, org):
    log(volunteer, org, EIGHT, days_ago=366)
    lapsed = services.read(volunteer)
    assert not lapsed[1].active and lapsed[1].recent_minutes == 0
    assert lapsed[0].level.number == 1  # Apple is never lost
    give_hours(volunteer, org, 100, first_day=400)
    standing, member = services.read(volunteer)
    assert standing.level.number == 5 and not member.active  # 108 h in all, none this year


def test_a_day_volunteered_exactly_365_days_ago_still_counts(volunteer, org):
    log(volunteer, org, EIGHT, days_ago=365)
    assert services.membership(volunteer).active
    assert not services.membership(volunteer, today=timezone.localdate() + timedelta(days=1)).active


def test_the_window_rolls_with_the_date_it_is_asked_on(volunteer, org):
    worked = timezone.localdate() - timedelta(days=30)
    log(volunteer, org, EIGHT, days_ago=30)
    assert services.membership(volunteer, today=worked + timedelta(days=365)).active
    assert not services.membership(volunteer, today=worked + timedelta(days=366)).active


def test_hours_inside_and_outside_the_window_are_not_added_together(volunteer, org):
    log(volunteer, org, 5 * 60, days_ago=20)
    log(volunteer, org, 5 * 60, days_ago=400)
    standing, member = services.read(volunteer)
    assert standing.minutes == 10 * 60 and standing.level.number == 1
    assert not member.active and member.minutes_to_active == 3 * 60
    log(volunteer, org, 3 * 60, days_ago=40)
    assert services.membership(volunteer).active


def test_only_verified_hours_make_a_member_active(volunteer, org):
    for status in ("pending", "declined", "withdrawn"):
        log(volunteer, org, EIGHT, days_ago=5, status=status)
    assert not services.membership(volunteer).active


def test_hours_verified_by_a_check_in_rule_make_a_member_active(volunteer, org):
    give_hours(volunteer, org, 8, auto_rule="geofence")
    assert services.membership(volunteer).active


def test_noted_hours_at_an_unclaimed_nonprofit_count_toward_nothing(volunteer):
    for days_ago in (3, 4, 5):  # three full days noted: 36 hours that nobody has verified
        SelfReportedHours.objects.create(
            user=volunteer,
            country="US",
            identifier="123456789",
            org_name="Example Pantry",
            worked_on=timezone.localdate() - timedelta(days=days_ago),
            minutes=12 * 60,
        )
    standing, member = services.read(volunteer)
    assert not member.active and member.recent_minutes == 0 and member.minutes_to_active == EIGHT
    assert standing.level.number == 0 and standing.minutes == 0
    check = services.check(services.make_token(services.card_for(volunteer)))
    assert check.valid and not check.membership.active and check.level.number == 0


def test_one_persons_hours_never_make_another_active(volunteer, stranger, org):
    give_hours(volunteer, org, 20)
    assert services.membership(volunteer).active and not services.membership(stranger).active


def test_status_is_read_again_each_time_and_one_read_serves_the_level_too(
    volunteer, org, django_assert_num_queries
):
    entry = log(volunteer, org, EIGHT, days_ago=2)
    with django_assert_num_queries(1):
        standing, member = services.read(volunteer)
    assert member.active and standing.level.number == 1
    entry.delete()  # a voided entry: nothing was remembered, so the next read says so
    standing, member = services.read(volunteer)
    assert not member.active and standing.level.number == 0


def test_the_level_and_the_status_are_never_stored(volunteer, org):
    names = {field.name for field in Card._meta.get_fields()}
    assert names == {"id", "user", "number", "created_at", "version", "reissues"}
    user_fields = {field.name for field in type(volunteer)._meta.get_fields()}
    assert not {"level", "active_member", "is_active_member", "membership"} & user_fields
    give_hours(volunteer, org, 40)
    volunteer.refresh_from_db()
    assert services.standing(volunteer).level.number == 3


def test_the_level_counts_all_verified_hours_while_active_counts_the_window(volunteer, org):
    give_hours(volunteer, org, 40, first_day=500)  # level 3, Banana, but long ago
    standing, member = services.read(volunteer)
    assert standing.level.number == 3 and not member.active
    give_hours(volunteer, org, 20)
    standing, member = services.read(volunteer)
    assert standing.level.number == 4 and member.active  # 60 h in all, 20 h this year
