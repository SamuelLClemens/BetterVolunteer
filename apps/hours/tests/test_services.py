"""Hours rules tests: the integrity limits when logging, who may withdraw or decide, the audit trail and the totals."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.hours import export, services
from apps.hours.models import HourEntry
from apps.orgs.services import RuleError

from .conftest import log_hours, member_of, yesterday


def test_logged_hours_wait_and_do_not_count_yet(org, volunteer):
    entry = log_hours(volunteer, org)
    assert entry.status == "pending"
    totals = services.totals_for_user(volunteer)
    assert (totals["verified"], totals["pending"]) == (None, 60)
    assert [step.action for step in entry.trail.all()] == ["submitted"]


def test_verified_hours_update_every_total_and_name_who_verified_them(org, volunteer, coordinator):
    entry = log_hours(volunteer, org, minutes=150)
    services.decide(member_of(org, coordinator), entry, "verified")
    entry.refresh_from_db()
    assert (entry.status, entry.decided_by, entry.decided_at is not None) == (
        "verified",
        coordinator,
        True,
    )
    mine = services.totals_for_user(volunteer)
    assert (mine["verified"], mine["pending"], mine["organizations"]) == (150, None, 1)
    theirs = services.totals_for_org(org)
    assert (theirs["verified"], theirs["volunteers"], theirs["waiting"]) == (150, 1, 0)
    steps = [(step.action, step.actor) for step in entry.trail.all()]
    assert steps == [("submitted", volunteer), ("verified", coordinator)]


@pytest.mark.parametrize(
    ("days", "minutes"),
    [(3, 60), (services.MAX_BACKDATE_DAYS + 1, 60), (1, 10), (1, 12 * 60 + 15)],
)
def test_dates_and_lengths_outside_the_limits_are_refused(org, volunteer, days, minutes):
    worked_on = timezone.now().date() + timedelta(days=days if days == 3 else -days)
    with pytest.raises(RuleError):
        log_hours(volunteer, org, worked_on=worked_on, minutes=minutes)
    assert not HourEntry.objects.exists()


def test_a_day_has_room_for_sixteen_hours_across_organizations(org, rival, volunteer):
    log_hours(volunteer, org, minutes=12 * 60)
    with pytest.raises(RuleError, match="room for at most"):
        log_hours(volunteer, rival, minutes=5 * 60)
    log_hours(volunteer, rival, minutes=4 * 60)  # exactly sixteen
    log_hours(volunteer, rival, worked_on=yesterday() - timedelta(days=1), minutes=60)


def test_the_same_hours_cannot_be_logged_twice(org, volunteer):
    log_hours(volunteer, org)
    with pytest.raises(RuleError, match="already logged"):
        log_hours(volunteer, org)
    log_hours(volunteer, org, minutes=75)


def test_waiting_hours_are_capped_per_nonprofit_and_in_all(org, rival, volunteer, monkeypatch):
    monkeypatch.setattr(services, "MAX_PENDING_PER_ORG", 2)
    monkeypatch.setattr(services, "MAX_PENDING", 3)
    for minutes in (30, 45):
        log_hours(volunteer, org, minutes=minutes)
    with pytest.raises(RuleError, match="Too many"):
        log_hours(volunteer, org, minutes=60)
    log_hours(volunteer, rival, minutes=30)
    with pytest.raises(RuleError, match="Too many"):
        log_hours(volunteer, rival, minutes=45)


def test_only_approved_nonprofits_take_hours(other_org, pending_org, volunteer):
    for organization in (other_org, pending_org):  # a business; a nonprofit still waiting
        with pytest.raises(RuleError, match="not taking hours"):
            log_hours(volunteer, organization)


def test_hours_for_a_day_need_the_sign_up_and_a_day_that_took_place(
    org, rival, held_day, volunteer, second_volunteer
):
    day_date = held_day.local_start.date()
    with pytest.raises(RuleError, match="you joined"):
        log_hours(second_volunteer, org, worked_on=day_date, event=held_day)
    with pytest.raises(RuleError, match="you joined"):
        log_hours(volunteer, rival, worked_on=day_date, event=held_day)  # another organization's
    with pytest.raises(RuleError, match="not the date"):
        log_hours(volunteer, org, worked_on=day_date - timedelta(days=2), event=held_day)
    with pytest.raises(RuleError, match="lasted 3 h"):
        log_hours(volunteer, org, worked_on=day_date, minutes=181, event=held_day)
    entry = log_hours(volunteer, org, worked_on=day_date, minutes=180, event=held_day)
    assert entry.event == held_day
    with pytest.raises(RuleError, match="already logged hours for that"):
        log_hours(volunteer, org, worked_on=day_date, minutes=60, event=held_day)


def test_hours_for_a_cancelled_or_future_day_are_refused(org, held_day, volunteer):
    held_day.status = "cancelled"
    held_day.save()
    with pytest.raises(RuleError, match="took place"):
        log_hours(volunteer, org, worked_on=held_day.local_start.date(), event=held_day)
    held_day.status, held_day.starts_at = "published", timezone.now() + timedelta(days=2)
    held_day.ends_at = held_day.starts_at + timedelta(hours=2)
    held_day.save()
    with pytest.raises(RuleError, match="took place"):
        log_hours(volunteer, org, worked_on=yesterday(), event=held_day)


def test_a_day_stops_waiting_for_hours_once_they_are_logged(org, held_day, volunteer):
    assert list(services.days_to_log(volunteer)) == [held_day]
    log_hours(volunteer, org, worked_on=held_day.local_start.date(), minutes=120, event=held_day)
    assert list(services.days_to_log(volunteer)) == []


def test_only_the_volunteer_withdraws_and_only_while_waiting(
    org, volunteer, second_volunteer, coordinator
):
    entry = log_hours(volunteer, org)
    with pytest.raises(RuleError, match="not your hours"):
        services.withdraw(second_volunteer, entry)
    services.withdraw(volunteer, entry)
    entry.refresh_from_db()
    assert entry.status == "withdrawn"
    assert [step.action for step in entry.trail.all()] == ["submitted", "withdrawn"]
    with pytest.raises(RuleError, match="still waiting"):
        services.withdraw(volunteer, entry)
    with pytest.raises(RuleError, match="already decided"):
        services.decide(member_of(org, coordinator), entry, "verified")
    assert services.totals_for_user(volunteer)["verified"] is None
    log_hours(volunteer, org)  # a withdrawn entry no longer blocks the same hours


def test_owners_admins_and_coordinators_decide_but_staff_do_not(
    org, volunteer, owner, admin_user, coordinator, staff_user
):
    for number, person in enumerate((owner, admin_user, coordinator)):
        entry = log_hours(volunteer, org, minutes=30 + 15 * number)
        services.decide(member_of(org, person), entry, "verified")
    entry = log_hours(volunteer, org, minutes=120)
    with pytest.raises(RuleError, match="Only owners, admins and coordinators"):
        services.decide(member_of(org, staff_user), entry, "verified")
    entry.refresh_from_db()
    assert (entry.status, entry.decided_by) == ("pending", None)


def test_people_of_another_organization_cannot_decide(org, rival, volunteer):
    entry = log_hours(volunteer, org)
    with pytest.raises(RuleError, match="another organization"):
        services.decide(member_of(rival, rival.memberships.get().user), entry, "verified")
    entry.refresh_from_db()
    assert entry.status == "pending"


def test_nobody_decides_their_own_hours(org, owner, coordinator):
    entry = log_hours(owner, org)  # an owner volunteering at their own organization
    with pytest.raises(RuleError, match="your own hours"):
        services.decide(member_of(org, owner), entry, "verified")
    services.decide(member_of(org, coordinator), entry, "verified")


def test_declining_needs_a_reason_and_does_not_count(org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    actor = member_of(org, coordinator)
    with pytest.raises(RuleError, match="Say why"):
        services.decide(actor, entry, "declined", "  ")
    services.decide(actor, entry, "declined", "No shift that day")
    entry.refresh_from_db()
    assert (entry.status, entry.decision_note) == ("declined", "No shift that day")
    assert services.totals_for_user(volunteer)["verified"] is None
    assert entry.trail.last().note == "No shift that day"
    with pytest.raises(RuleError, match="already decided"):
        services.decide(actor, entry, "verified")  # a decision is final


def test_a_decision_in_an_unapproved_organization_is_refused(org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    org.status = "closed"
    org.save()
    with pytest.raises(RuleError, match="not taking hours"):
        services.decide(member_of(org, coordinator), entry, "verified")


def test_old_waiting_hours_are_overdue_and_listed_first(org, volunteer, second_volunteer):
    old = log_hours(volunteer, org, minutes=30)
    HourEntry.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timedelta(days=services.OVERDUE_DAYS + 1)
    )
    fresh = log_hours(second_volunteer, org)
    overdue, waiting = services.queue(org)
    assert (overdue, waiting) == ([old], [fresh])
    totals = services.totals_for_org(org)
    assert (totals["waiting"], totals["overdue"]) == (2, 1)


def test_the_export_lists_hours_with_their_trail(org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    services.decide(member_of(org, coordinator), entry, "verified")
    (row,) = export.rows(volunteer)
    assert (row["organization"], row["minutes"], row["status"]) == ("City Shelter", 60, "verified")
    assert [step["action"] for step in row["trail"]] == ["submitted", "verified"]
    assert "cora" not in str(row).lower()  # the verifier's name is not part of the volunteer's data
