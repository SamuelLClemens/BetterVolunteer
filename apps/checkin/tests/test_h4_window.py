"""H4 tests, a hand-logged entry inside a clean check-in verifies by a named rule, and hours a check-in already made are never logged twice."""

import pytest

from apps.checkin import recover, services
from apps.checkin.models import CheckIn
from apps.hours.models import HourEntry

from .conftest import INSIDE, arrive, leave
from .h4 import NOW, at, evening, log, newest  # noqa: F401  (`evening` sets the clock for every test here)

# --- A hand-logged entry inside a clean check-in ---------------------------------------------------


@pytest.fixture
def stay(volunteer, held):
    """A clean check-in and check-out (09:07 to 11:50) that made no hours, as when a limit stopped them."""
    return CheckIn.objects.create(
        event=held,
        user=volunteer,
        checked_in_at=at(held, 7),
        checked_out_at=at(held, 170),
        in_method="location",
        out_method="location",
        in_inside=True,
        out_inside=True,
        outcome="no_hours",
        note="limit",
        readings_inside=2,
        last_inside_at=at(held, 170),
    )


def test_a_hand_logged_entry_inside_a_clean_check_in_verifies_by_a_named_rule(
    client, volunteer, org, stay
):
    client.force_login(volunteer)
    log(client, stay.event, "09:15", "11:30", org=org)
    entry = newest(volunteer)
    assert (entry.status, entry.auto_rule, entry.decided_by) == ("verified", "checkin_window", None)
    assert entry.get_auto_rule_display().startswith("Inside the venue radius for the whole time")
    assert volunteer.checkins.get().outcome == "no_hours"  # a finished check-in is left as it was


@pytest.mark.parametrize(
    ("start", "end"), [("09:00", "11:30"), ("09:15", "12:00"), ("08:00", "10:00")]
)
def test_time_outside_the_check_in_waits_for_the_team(client, volunteer, org, stay, start, end):
    client.force_login(volunteer)
    log(client, stay.event, start, end, org=org)
    assert newest(volunteer).status == "pending"


def test_another_nonprofit_gets_no_rule_from_this_check_in(client, volunteer, rival, stay):
    client.force_login(volunteer)
    log(client, stay.event, "09:15", "11:30", org=rival)
    assert newest(volunteer).status == "pending"


def test_a_flagged_check_in_is_not_clean(client, volunteer, org, stay):
    CheckIn.objects.update(flags=["impossible_speed"])
    client.force_login(volunteer)
    log(client, stay.event, "09:15", "11:30", org=org)
    assert newest(volunteer).status == "pending"


def test_hand_logged_hours_without_clock_times_are_never_verified_by_rule(volunteer, org, stay):
    entry = HourEntry.objects.create(
        user=volunteer, org=org, worked_on=stay.event.local_start.date(), minutes=60
    )
    assert recover.settle(entry) == "" and entry.status == "pending"


# --- Hours a check-in already made -------------------------------------------------------------


def test_hours_a_check_in_made_are_never_logged_twice(client, volunteer, org, held):
    arrive(volunteer, held, INSIDE, minutes=7)
    leave(volunteer, held, INSIDE, minutes=170)
    made = newest(volunteer)
    assert made.auto_rule == "geofence"
    client.force_login(volunteer)
    response = log(client, held, "10:00", "11:00", org=org)  # inside what the check-in credited
    assert response.status_code == 200 and "overlap" in response.content.decode()
    assert HourEntry.objects.filter(user=volunteer).count() == 1


def test_the_same_holds_for_hours_made_before_clock_times_were_kept(client, volunteer, org, held):
    arrive(volunteer, held, INSIDE, minutes=7)
    leave(volunteer, held, INSIDE, minutes=170)
    HourEntry.objects.update(starts_at=None, ends_at=None, tz=None)  # as an entry from before H2
    client.force_login(volunteer)
    response = log(client, held, "10:00", "11:00", org=org)
    assert response.status_code == 200 and "overlap" in response.content.decode()
    assert HourEntry.objects.filter(user=volunteer).count() == 1


def test_the_hours_of_a_check_in_do_not_block_other_times(client, volunteer, org, held):
    arrive(volunteer, held, INSIDE, minutes=7)
    leave(volunteer, held, INSIDE, minutes=170)
    HourEntry.objects.update(starts_at=None, ends_at=None, tz=None)
    client.force_login(volunteer)
    assert log(client, held, "13:00", "14:00", org=org).status_code == 302  # after the stay


def test_a_check_in_cannot_be_made_again_once_hours_were_logged_for_the_day(volunteer, held):
    services.check_in(volunteer, held, INSIDE, now=at(held, 7))
    services.check_out(volunteer, held, INSIDE, now=at(held, 170))
    assert services.state_for(volunteer, held, NOW).kind == "done"
