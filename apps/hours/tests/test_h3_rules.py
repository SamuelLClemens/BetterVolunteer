"""H3 tests, edit with history: a waiting entry is edited in place with a trail line for each change, a verified one is corrected by a new waiting entry that replaces it only once verified, decided entries are never rewritten, and every limit still applies."""

from datetime import date, time, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.hours import clock, edits, export, services
from apps.hours.models import HourEntry
from apps.orgs.services import RuleError

from .conftest import log_hours, member_of, yesterday


def verified(org, user, coordinator, **fields):
    entry = log_hours(user, org, **fields)
    services.decide(member_of(org, coordinator), entry, "verified")
    entry.refresh_from_db()
    return entry


def lines(entry, action="edited"):
    return [step.note for step in entry.trail.filter(action=action)]


def timed(user, org, start, end, day=None):
    day = day or yesterday()
    window = clock.window_for(
        day, time.fromisoformat(start), time.fromisoformat(end), clock.zone_for(org)
    )
    return services.log(user, org, day, window.minutes, "", window=window)


def test_a_waiting_entry_is_edited_in_place_with_a_trail_line_for_each_change(org, volunteer):
    entry = log_hours(volunteer, org)
    edits.edit(volunteer, entry, yesterday(), 120, "Packed and sorted boxes")
    entry.refresh_from_db()
    assert (entry.minutes, entry.description, entry.status) == (
        120,
        "Packed and sorted boxes",
        "pending",
    )
    assert lines(entry) == [
        "Length: was 1 h, now 2 h",
        "Description: was Packed boxes, now Packed and sorted boxes",
    ]
    assert HourEntry.objects.count() == 1  # the same row, not a new one


def test_an_edit_that_changes_nothing_adds_nothing(org, volunteer):
    entry = log_hours(volunteer, org)
    with pytest.raises(RuleError, match="Nothing changed"):
        edits.edit(volunteer, entry, yesterday(), 60, "Packed boxes")
    assert entry.trail.count() == 1


def test_the_date_and_the_times_are_edited_too(org, volunteer):
    entry = timed(volunteer, org, "09:00", "10:00")
    earlier = yesterday() - timedelta(days=1)
    window = clock.window_for(earlier, time(13, 0), time(15, 30), clock.zone_for(org))
    edits.edit(volunteer, entry, earlier, window.minutes, "", window)
    entry.refresh_from_db()
    assert (entry.worked_on, entry.minutes, entry.local_times[0].time()) == (
        earlier,
        150,
        time(13, 0),
    )
    assert [n.split(":")[0] for n in lines(entry)] == ["Date", "Length", "Time"]
    assert lines(entry)[2] == "Time: was 9 a.m. – 10 a.m., now 1 p.m. – 3:30 p.m."


@pytest.mark.parametrize("status", ["verified", "declined", "withdrawn"])
def test_only_a_waiting_entry_is_edited(org, volunteer, coordinator, status):
    entry = log_hours(volunteer, org)
    if status == "withdrawn":
        services.withdraw(volunteer, entry)
    else:
        services.decide(member_of(org, coordinator), entry, status, "No record of it")
    with pytest.raises(RuleError, match="still waiting"):
        edits.edit(volunteer, entry, yesterday(), 120, "More")
    entry.refresh_from_db()
    assert entry.minutes == 60 and entry.status == status


def test_nobody_edits_another_persons_entry(org, volunteer, second_volunteer):
    entry = log_hours(volunteer, org)
    with pytest.raises(RuleError, match="not your hours"):
        edits.edit(second_volunteer, entry, yesterday(), 120, "Mine now")
    with pytest.raises(RuleError, match="not your hours"):
        edits.ask_to_correct(second_volunteer, entry, yesterday(), 120)
    entry.refresh_from_db()
    assert entry.minutes == 60


def test_a_check_in_entry_is_not_edited(org, volunteer):
    entry = log_hours(volunteer, org)
    HourEntry.objects.filter(pk=entry.pk).update(source="location")
    with pytest.raises(RuleError, match="check-in"):
        edits.edit(volunteer, entry, yesterday(), 120, "More")


def test_an_edit_keeps_every_limit_and_does_not_clash_with_itself(org, rival, volunteer):
    entry = log_hours(volunteer, org, minutes=60)
    log_hours(volunteer, rival, minutes=8 * 60)
    log_hours(volunteer, rival, minutes=7 * 60)
    with pytest.raises(RuleError, match="room for at most 16 h"):
        edits.edit(volunteer, entry, yesterday(), 2 * 60, "Too much")
    edits.edit(
        volunteer, entry, yesterday(), 60, "Same length, new words"
    )  # its own 1 h is not a duplicate of itself
    with pytest.raises(RuleError, match="at least"):
        edits.edit(volunteer, entry, yesterday(), 5, "Short")


def test_timed_hours_may_be_moved_over_their_own_old_time_but_not_over_others(org, volunteer):
    first = timed(volunteer, org, "09:00", "11:00")
    timed(volunteer, org, "13:00", "14:00")
    day, zone = yesterday(), clock.zone_for(org)
    longer = clock.window_for(day, time(9, 0), time(12, 0), zone)
    edits.edit(
        volunteer, first, day, longer.minutes, "Packed boxes", longer
    )  # grows over its own old end
    clash = clock.window_for(day, time(9, 0), time(13, 30), zone)
    with pytest.raises(RuleError, match="overlap"):
        edits.edit(volunteer, first, day, clash.minutes, "Packed boxes", clash)


def test_an_entry_with_a_correction_waiting_is_not_corrected_twice(org, volunteer, coordinator):
    entry = verified(org, volunteer, coordinator, minutes=180)
    edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    with pytest.raises(RuleError, match="already waiting"):
        edits.ask_to_correct(volunteer, entry, yesterday(), 120, "Packed boxes")


def test_a_verified_entry_keeps_counting_until_its_correction_is_verified(
    org, volunteer, coordinator
):
    entry = verified(org, volunteer, coordinator, minutes=180)
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    assert (new.status, new.corrects_id, new.source) == ("pending", entry.pk, "manual")
    totals = services.totals_for_user(volunteer)
    assert (totals["verified"], totals["pending"]) == (
        180,
        None,
    )  # a correction replaces hours, it adds none to the waiting total
    assert lines(entry, "asked") == ["Length: was 3 h, now 4 h"]
    services.decide(member_of(org, coordinator), new, "verified")
    entry.refresh_from_db()
    assert entry.status == "corrected" and entry.minutes == 180  # history keeps the old values
    totals = services.totals_for_user(volunteer)
    assert (totals["verified"], totals["pending"]) == (240, None)
    assert [step.action for step in entry.trail.all()] == [
        "submitted",
        "verified",
        "asked",
        "corrected",
    ]
    assert entry.trail.last().actor == coordinator


def test_a_declined_correction_leaves_the_verified_entry_standing(org, volunteer, coordinator):
    entry = verified(org, volunteer, coordinator, minutes=180)
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    services.decide(member_of(org, coordinator), new, "declined", "We recorded three hours")
    entry.refresh_from_db()
    new.refresh_from_db()
    assert (entry.status, new.status) == ("verified", "declined")
    assert services.totals_for_user(volunteer)["verified"] == 180
    with pytest.raises(RuleError, match="still waiting"):
        edits.edit(volunteer, new, yesterday(), 200, "Again")  # a declined entry is final
    again = edits.ask_to_correct(
        volunteer, entry, yesterday(), 200, "Packed boxes"
    )  # a new ask is a new entry
    assert again.corrects_id == entry.pk


def test_a_withdrawn_correction_leaves_the_verified_entry_standing(org, volunteer, coordinator):
    entry = verified(org, volunteer, coordinator, minutes=180)
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    services.withdraw(volunteer, new)
    assert services.totals_for_user(volunteer)["verified"] == 180
    assert edits.open_correction(entry) is None


@pytest.mark.parametrize("status", ["pending", "declined", "withdrawn"])
def test_only_a_verified_entry_is_corrected(org, volunteer, coordinator, status):
    entry = log_hours(volunteer, org)
    if status == "withdrawn":
        services.withdraw(volunteer, entry)
    elif status == "declined":
        services.decide(member_of(org, coordinator), entry, "declined", "No record of it")
    with pytest.raises(RuleError, match="Only verified hours"):
        edits.ask_to_correct(volunteer, entry, yesterday(), 120, "More")


def test_a_corrected_entry_is_final_but_its_replacement_can_be_corrected(
    org, volunteer, coordinator
):
    entry = verified(org, volunteer, coordinator, minutes=180)
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    services.decide(member_of(org, coordinator), new, "verified")
    with pytest.raises(RuleError, match="Only verified hours"):
        edits.ask_to_correct(volunteer, entry, yesterday(), 300, "Packed boxes")
    newer = edits.ask_to_correct(volunteer, new, yesterday(), 300, "Packed boxes")
    services.decide(member_of(org, coordinator), newer, "verified")
    assert services.totals_for_user(volunteer)["verified"] == 300
    assert HourEntry.objects.filter(user=volunteer, status="corrected").count() == 2


def test_a_correction_is_decided_by_someone_else_like_any_hours(org, owner, coordinator, other_org):
    entry = verified(org, owner, coordinator, minutes=180)
    new = edits.ask_to_correct(owner, entry, yesterday(), 240, "Packed boxes")
    with pytest.raises(RuleError, match="own hours"):
        services.decide(member_of(org, owner), new, "verified")
    with pytest.raises(RuleError, match="another organization"):
        services.decide(
            member_of(other_org, other_org.memberships.get(role="owner").user), new, "verified"
        )
    assert HourEntry.objects.get(pk=entry.pk).status == "verified"


def test_a_waiting_correction_is_edited_without_clashing_with_what_it_corrects(
    org, volunteer, coordinator
):
    entry = verified(org, volunteer, coordinator, minutes=180)
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    edits.edit(
        volunteer, new, yesterday(), 180, "Packed boxes, as first logged"
    )  # equal to the verified one: not a duplicate of it
    new.refresh_from_db()
    assert new.minutes == 180 and new.corrects_id == entry.pk


def test_a_correction_of_a_volunteer_day_sits_beside_its_entry_until_decided(
    org, volunteer, coordinator, held_day
):
    entry = services.log(volunteer, org, held_day.local_start.date(), 120, "", held_day)
    services.decide(member_of(org, coordinator), entry, "verified")
    new = edits.ask_to_correct(volunteer, entry, held_day.local_start.date(), 150, "Packed boxes")
    assert new.event_id == held_day.pk
    services.decide(member_of(org, coordinator), new, "verified")
    assert HourEntry.objects.filter(user=volunteer, event=held_day, status="verified").count() == 1
    with pytest.raises(RuleError, match="already logged hours for that volunteer day"):
        services.log(
            volunteer, org, held_day.local_start.date(), 60, "", held_day
        )  # one entry per day still holds


def test_the_database_allows_one_waiting_correction_per_entry(org, volunteer, coordinator):
    entry = verified(org, volunteer, coordinator, minutes=180)
    edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    with pytest.raises(IntegrityError), transaction.atomic():
        HourEntry.objects.create(
            user=volunteer, org=org, worked_on=yesterday(), minutes=200, corrects=entry
        )


def test_a_correction_follows_the_sixty_day_limit(org, volunteer, coordinator):
    old = timezone.now().date() - timedelta(days=70)
    entry = HourEntry.objects.create(
        user=volunteer,
        org=org,
        worked_on=old,
        minutes=60,
        status="verified",
        decided_at=timezone.now(),
    )
    with pytest.raises(RuleError, match="older than 60 days"):
        edits.ask_to_correct(volunteer, entry, old, 120, "Packed boxes")


def test_a_waiting_entry_is_edited_within_sixty_days_of_the_day_it_was_written(org, volunteer):
    entry = log_hours(volunteer, org, worked_on=timezone.now().date() - timedelta(days=59))
    HourEntry.objects.filter(pk=entry.pk).update(created_at=timezone.now() - timedelta(days=3))
    entry.refresh_from_db()
    edits.edit(
        volunteer, entry, entry.worked_on, 90, "Packed boxes"
    )  # day 62 now, but it was written on day 59
    entry.refresh_from_db()
    assert entry.minutes == 90


def test_the_export_carries_the_notes_and_the_link(org, volunteer, coordinator):
    entry = verified(org, volunteer, coordinator, minutes=180)
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    services.decide(member_of(org, coordinator), new, "verified")
    rows = {row["id"]: row for row in export.rows(volunteer)}
    assert rows[new.pk]["corrects"] == entry.pk and rows[entry.pk]["status"] == "corrected"
    assert "Length: was 3 h, now 4 h" in [step["note"] for step in rows[entry.pk]["trail"]]
    assert date.fromisoformat(rows[entry.pk]["date"]) == yesterday()
