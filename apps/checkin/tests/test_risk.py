"""Risk flag tests: impossible speed between check-ins, repeated identical positions, check-out before check-in, and outside the radius (each flag alone, and each not raised by honest behaviour)."""

from datetime import timedelta

from django.utils import timezone

from apps.checkin import risk, services
from apps.checkin.models import CheckIn
from apps.events.models import SignUp

from .conftest import INSIDE, OUTSIDE, TEL_AVIV, arrive, leave, make_day, running_day_for


def seen_at(user, day, when, **fields):
    """An earlier check-in row, as if it happened at `when` (open unless the fields say otherwise)."""
    return CheckIn.objects.create(
        user=user, event=day, checked_in_at=when, in_method="location", **fields
    )


# --- Outside the radius ------------------------------------------------------------------------


def test_outside_the_radius_is_flagged_at_check_in_and_inside_is_not(
    volunteer, second_volunteer, running_day
):
    SignUp.objects.create(event=running_day, user=second_volunteer)
    assert arrive(volunteer, running_day, OUTSIDE).flags == ["outside_radius"]
    assert arrive(second_volunteer, running_day, INSIDE).flags == []


def test_the_edge_of_the_radius_is_inside(org, volunteer):
    day = running_day_for(org, volunteer, radius_m=100)
    # 0.0008 degrees of latitude is about 89 m from the pin; 0.0012 is about 133 m
    assert arrive(volunteer, day, type(INSIDE)(30.2680, -97.7431, 5)).flags == []
    other = running_day_for(org, volunteer, hours_ago=1, radius_m=100)
    assert arrive(volunteer, other, type(INSIDE)(30.2684, -97.7431, 5)).flags == ["outside_radius"]


# --- Impossible speed --------------------------------------------------------------------------


def test_a_second_venue_too_far_away_for_the_time_between_is_flagged(org, volunteer, running_day):
    far = running_day_for(org, volunteer, hours_ago=3, **TEL_AVIV)  # some 10,000 km from Austin
    seen_at(volunteer, far, running_day.starts_at, in_inside=True)
    mine = arrive(volunteer, running_day, minutes=60)  # an hour later: faster than any flight
    assert "impossible_speed" in mine.flags


def test_being_at_two_far_apart_venues_at_once_is_impossible(org, volunteer, running_day):
    far = running_day_for(org, volunteer, hours_ago=3, **TEL_AVIV)
    seen_at(volunteer, far, running_day.starts_at + timedelta(minutes=30))
    assert risk.impossible_speed(
        volunteer, running_day, running_day.starts_at + timedelta(minutes=5)
    )


def test_a_trip_at_a_possible_speed_is_not_flagged(org, volunteer, running_day):
    near = running_day_for(org, volunteer, hours_ago=5, latitude="31.2672", longitude="-97.7431")
    left = running_day.starts_at - timedelta(hours=3)  # about 111 km away: 37 km/h
    seen_at(volunteer, near, left, checked_out_at=left, outcome="verified", in_inside=True)
    assert "impossible_speed" not in arrive(volunteer, running_day).flags


def test_venues_a_short_walk_apart_never_raise_the_flag(org, volunteer, running_day):
    next_door = running_day_for(org, volunteer, hours_ago=3, latitude="30.268000")
    seen_at(volunteer, next_door, running_day.starts_at)
    assert not risk.impossible_speed(
        volunteer, running_day, running_day.starts_at + timedelta(seconds=1)
    )


def test_old_check_ins_and_other_people_are_not_compared(
    org, volunteer, second_volunteer, running_day
):
    far = running_day_for(org, second_volunteer, hours_ago=3, **TEL_AVIV)
    seen_at(second_volunteer, far, running_day.starts_at)
    assert not risk.impossible_speed(
        volunteer, running_day, running_day.starts_at + timedelta(minutes=5)
    )
    seen_at(
        volunteer, far, running_day.starts_at - timedelta(days=3)
    )  # beyond the 24-hour look-back
    assert not risk.impossible_speed(
        volunteer, running_day, running_day.starts_at + timedelta(minutes=5)
    )


# --- Repeated identical positions --------------------------------------------------------------


def earlier_readings(user, org, count, distance, accuracy, **fields):
    """`count` check-ins on other days at the same venue, each with the same reading."""
    for number in range(count):
        day = make_day(org, starts_at=timezone.now() - timedelta(days=10 + number))
        seen_at(user, day, day.starts_at, in_distance_m=distance, in_accuracy_m=accuracy, **fields)


def test_the_same_reading_to_the_metre_a_third_time_is_flagged(org, volunteer, running_day):
    _inside, distance, accuracy = services.measure(running_day, INSIDE)
    earlier_readings(volunteer, org, 2, distance, accuracy)
    assert "repeated_position" in arrive(volunteer, running_day).flags


def test_two_matches_are_needed_and_the_reading_must_be_identical(org, volunteer, running_day):
    _inside, distance, accuracy = services.measure(running_day, INSIDE)
    earlier_readings(volunteer, org, 1, distance, accuracy)
    assert not risk.repeated_reading(volunteer, running_day, distance, accuracy)
    earlier_readings(volunteer, org, 1, distance + 1, accuracy)  # a metre different: honest drift
    assert not risk.repeated_reading(volunteer, running_day, distance, accuracy)
    assert not risk.repeated_reading(volunteer, running_day, None, None)


def test_readings_at_other_venues_and_by_other_people_do_not_count(
    org, volunteer, second_volunteer, running_day
):
    _inside, distance, accuracy = services.measure(running_day, INSIDE)
    earlier_readings(second_volunteer, org, 3, distance, accuracy)  # someone else's readings
    for number in range(3):  # the same numbers, at a different venue
        day = make_day(
            org,
            starts_at=timezone.now() - timedelta(days=30 + number),
            latitude="31.0",
            longitude="-96.0",
        )
        seen_at(volunteer, day, day.starts_at, in_distance_m=distance, in_accuracy_m=accuracy)
    assert not risk.repeated_reading(volunteer, running_day, distance, accuracy)


def test_a_check_out_identical_to_the_check_in_counts_as_a_repeat(org, volunteer, running_day):
    _inside, distance, accuracy = services.measure(running_day, INSIDE)
    earlier_readings(volunteer, org, 1, distance, accuracy)
    arrive(volunteer, running_day)  # the second identical reading: not flagged yet
    mine = leave(volunteer, running_day)  # the same reading again: the third
    assert mine.flags == ["repeated_position"] and mine.outcome == "review"


# --- Check-out before check-in -----------------------------------------------------------------


def test_a_check_out_dated_before_the_check_in_is_flagged_and_earns_no_hours(
    volunteer, running_day
):
    mine = arrive(volunteer, running_day, minutes=60)
    before = running_day.starts_at + timedelta(minutes=30)
    mine = leave(volunteer, running_day, at=before)
    assert mine.flags == ["checkout_before_checkin"]
    assert mine.outcome == "no_hours" and mine.entry is None and "before the check-in" in mine.note
    assert mine.checked_out_at == before and mine.checked_out_at < mine.checked_in_at


def test_a_check_out_at_the_same_instant_counts_as_before(volunteer, running_day):
    mine = arrive(volunteer, running_day, minutes=60)
    mine = leave(volunteer, running_day, at=mine.checked_in_at)
    assert mine.flags == ["checkout_before_checkin"] and mine.outcome == "no_hours"


def test_the_ordering_rule_needs_a_check_out_strictly_after_the_check_in():
    moment = timezone.now()
    assert risk.out_of_order(moment, moment) and risk.out_of_order(
        moment, moment - timedelta(seconds=1)
    )
    assert not risk.out_of_order(moment, moment + timedelta(seconds=1))


def test_a_later_stamp_cannot_move_the_check_out_into_the_future(volunteer, running_day):
    arrive(volunteer, running_day)
    now = running_day.starts_at + timedelta(minutes=120)
    mine = leave(volunteer, running_day, at=now + timedelta(hours=5))
    assert mine.checked_out_at == now and mine.flags == []
