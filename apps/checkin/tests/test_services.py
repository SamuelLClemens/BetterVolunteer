"""Check-in rules tests: who may check in and when, the geofence verdict at each end, the hours each outcome creates, and that no position is kept."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.checkin import rotating, services
from apps.checkin.models import CheckIn
from apps.events.models import SignUp
from apps.hours import services as hours
from apps.hours.models import HourAudit, HourEntry
from apps.orgs.services import RuleError

from .conftest import INSIDE, OUTSIDE, VAGUE, arrive, leave, make_day, member_of, running_day_for


def test_only_people_who_joined_a_running_day_can_check_in(org, volunteer, stranger, running_day):
    assert services.state_for(volunteer, running_day).kind == "ready"
    assert services.state_for(stranger, running_day).kind == "closed"
    with pytest.raises(RuleError, match="Join this volunteer day"):
        services.check_in(stranger, running_day, INSIDE)
    assert not CheckIn.objects.exists()


def test_check_in_opens_half_an_hour_before_and_closes_when_the_day_ends(org, volunteer):
    soon = make_day(org, starts_at=timezone.now() + timedelta(hours=2))
    SignUp.objects.create(event=soon, user=volunteer)
    state = services.state_for(volunteer, soon)
    assert state.kind == "soon" and "Check-in opens at" in state.reason
    just_open = services.state_for(volunteer, soon, now=soon.starts_at - timedelta(minutes=29))
    assert just_open.kind == "ready"
    over = services.state_for(volunteer, soon, now=soon.ends_at + timedelta(minutes=1))
    assert over.kind == "closed" and "has ended" in over.reason
    with pytest.raises(RuleError, match="opens at"):
        services.check_in(volunteer, soon, INSIDE)


def test_a_cancelled_day_and_an_unapproved_organization_cannot_be_checked_into(
    org, volunteer, running_day
):
    running_day.status = "cancelled"
    running_day.save()
    assert services.state_for(volunteer, running_day).kind == "closed"
    running_day.status = "published"
    running_day.save()
    org.status = "pending"
    org.save()
    assert services.state_for(volunteer, running_day).kind == "closed"


def test_inside_at_both_ends_verifies_the_hours_and_names_the_rule(volunteer, running_day):
    mine = arrive(volunteer, running_day)
    assert mine.is_open and mine.flags == [] and mine.in_inside is True
    mine = leave(volunteer, running_day)
    assert mine.outcome == "verified" and mine.flags == []
    entry = mine.entry
    assert (entry.status, entry.source, entry.minutes) == ("verified", "location", 115)
    assert entry.auto_rule == "geofence" and entry.is_automatic
    assert entry.decided_by is None and entry.decided_at is not None
    assert entry.worked_on == running_day.local_start.date() and entry.event == running_day
    step = HourAudit.objects.get(entry=entry, action="verified")
    assert step.actor is None and "Inside the venue radius" in step.note
    assert hours.totals_for_user(volunteer)["verified"] == 115


def test_the_venue_code_changes_the_rule_and_the_source(volunteer, running_day):
    token = rotating.make(running_day)
    arrive(volunteer, running_day, token=token)
    mine = leave(volunteer, running_day)
    assert mine.in_method == "qr" and mine.entry.source == "qr"
    assert mine.entry.auto_rule == "qr_geofence" and mine.outcome == "verified"


def test_a_stale_or_foreign_code_is_refused(volunteer, running_day, org):
    other = running_day_for(org, volunteer, hours_ago=1)
    with pytest.raises(RuleError, match="expired"):
        arrive(volunteer, running_day, token="not-a-code")
    with pytest.raises(RuleError, match="expired"):
        arrive(volunteer, running_day, token=rotating.make(other))  # a code for another day
    assert not CheckIn.objects.exists()


def test_outside_the_radius_goes_to_the_review_queue(volunteer, running_day, coordinator, org):
    arrive(volunteer, running_day, OUTSIDE)
    mine = leave(volunteer, running_day)
    assert mine.outcome == "review" and mine.flags == ["outside_radius"]
    entry = mine.entry
    assert entry.status == "pending" and entry.auto_rule == "" and not entry.is_automatic
    assert entry.source == "location"
    flagged = HourAudit.objects.get(entry=entry, action="flagged")
    assert flagged.actor is None and "Outside the venue radius" in flagged.note
    waiting = hours.queue(org)[1]
    assert entry in waiting  # the coordinator's queue, where a person decides it
    hours.decide(member_of(org, coordinator), entry, "verified")
    entry.refresh_from_db()
    assert entry.status == "verified" and entry.decided_by == coordinator and not entry.is_automatic


def test_leaving_the_radius_before_check_out_is_also_reviewed(volunteer, running_day):
    arrive(volunteer, running_day)
    mine = leave(volunteer, running_day, OUTSIDE)
    assert mine.outcome == "review" and mine.flags == ["outside_radius"]
    assert (mine.in_inside, mine.out_inside) == (True, False)


def test_no_position_or_a_vague_one_is_reviewed_never_verified(volunteer, running_day):
    mine = arrive(volunteer, running_day, None)
    assert mine.in_inside is None and mine.flags == ["no_position"]
    assert leave(volunteer, running_day).outcome == "review"


def test_a_vague_position_counts_as_not_shared(volunteer, running_day):
    mine = arrive(volunteer, running_day, VAGUE)
    assert mine.in_inside is None and mine.in_distance_m is None and mine.flags == ["no_position"]


def test_only_the_distance_and_accuracy_are_kept_never_the_position(volunteer, running_day):
    arrive(volunteer, running_day)
    mine = leave(volunteer, running_day)
    names = {field.name for field in CheckIn._meta.get_fields()}
    assert not names & {"lat", "lng", "latitude", "longitude", "position", "coordinates"}
    assert 0 < mine.in_distance_m < 20 and mine.in_accuracy_m == 12
    rows = [
        json.dumps(list(model.objects.values()), default=str)
        for model in (CheckIn, HourEntry, HourAudit)
    ]
    for stored in rows:
        assert "30.26725" not in stored and "97.7431" not in stored


def test_credit_covers_only_the_time_inside_the_days_window(volunteer, running_day):
    early = services.check_in(
        volunteer, running_day, INSIDE, now=running_day.starts_at - timedelta(minutes=20)
    )
    assert early.checked_in_at < running_day.starts_at
    mine = leave(
        volunteer, running_day, minutes=25
    )  # 20 minutes early, out 25 minutes in: 25 credited
    assert mine.entry.minutes == 25


def test_leaving_within_the_first_quarter_hour_records_no_hours(volunteer, running_day):
    arrive(volunteer, running_day, minutes=0)
    mine = leave(volunteer, running_day, minutes=10)
    assert mine.outcome == "no_hours" and mine.entry is None
    assert "less than 15 min" in mine.note and not HourEntry.objects.exists()


def test_the_hours_limits_still_apply_to_a_check_in(volunteer, running_day, org):
    day_date = running_day.local_start.date()
    for minutes in (12 * 60, 3 * 60 + 50):  # leaves 10 minutes of the 16-hour day
        hours.log(volunteer, org, day_date, minutes, "Packed boxes")
    arrive(volunteer, running_day)
    mine = leave(volunteer, running_day)
    assert mine.outcome == "no_hours" and "room for at most" in mine.note
    assert mine.entry is None and HourEntry.objects.filter(event=running_day).count() == 0


def test_check_out_needs_a_check_in_and_the_window(volunteer, running_day):
    with pytest.raises(RuleError, match="not checked in"):
        leave(volunteer, running_day)
    arrive(volunteer, running_day)
    late = running_day.ends_at + services.LATE + timedelta(minutes=1)
    with pytest.raises(RuleError, match="time to check out has passed"):
        services.check_out(volunteer, running_day, INSIDE, now=late)
    assert services.state_for(volunteer, running_day, now=late).kind == "lapsed"


def test_one_check_in_per_person_per_day(volunteer, running_day):
    arrive(volunteer, running_day)
    with pytest.raises(RuleError, match="already checked in"):
        arrive(volunteer, running_day)
    leave(volunteer, running_day)
    with pytest.raises(RuleError, match="already checked out"):
        arrive(volunteer, running_day, minutes=130)
    assert CheckIn.objects.count() == 1


def test_hours_logged_by_hand_for_the_day_close_check_in(volunteer, running_day, org):
    hours.log(volunteer, org, running_day.local_start.date(), 60, "By hand", running_day)
    state = services.state_for(volunteer, running_day)
    assert state.kind == "closed" and "already logged hours" in state.reason


def test_each_person_has_their_own_check_in(volunteer, second_volunteer, running_day):
    SignUp.objects.create(event=running_day, user=second_volunteer)
    arrive(volunteer, running_day)
    arrive(second_volunteer, running_day, OUTSIDE)
    assert leave(volunteer, running_day).outcome == "verified"
    assert leave(second_volunteer, running_day).outcome == "review"


def test_the_live_board_lists_only_the_organizations_own_days_in_progress(
    org, rival, volunteer, running_day
):
    arrive(volunteer, running_day, OUTSIDE)
    board = services.live_days(org)
    assert [d["event"] for d in board] == [running_day]
    assert (board[0]["here"], board[0]["left"], board[0]["missing"], board[0]["flagged"]) == (
        1,
        0,
        0,
        1,
    )
    assert services.live_days(rival) == []
    finished = running_day_for(org, volunteer, hours_ago=30)  # long over: not on the board
    assert finished not in [d["event"] for d in services.live_days(org)]


def test_the_now_card_finds_a_joined_day_that_is_open(volunteer, stranger, running_day):
    assert services.now_for(volunteer).event == running_day
    assert services.now_for(stranger) is None
    arrive(volunteer, running_day)
    assert services.now_for(volunteer).kind == "here"
    leave(volunteer, running_day)
    assert services.now_for(volunteer) is None
