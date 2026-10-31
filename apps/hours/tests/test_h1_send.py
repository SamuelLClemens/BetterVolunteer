"""H1 tests, sending: approving a claim sends each ticked note once, the 60 days run from the day it was noted, limits that still apply leave it waiting with a message, and the team's queue says "Noted on"."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.hours import selfreport, services
from apps.hours.models import HourEntry, SelfReportedHours
from apps.orgs import services as orgs
from apps.orgs.models import Membership
from apps.orgs.services import RuleError

from .conftest import FOOD_BANK, claim_for, log_hours, member_of, yesterday

pytestmark = pytest.mark.usefixtures("us_registry")


def note(user, minutes=60, when=None, tick=True, number=FOOD_BANK):
    return selfreport.report(user, "US", number, when or yesterday(), minutes, "Sorted", tick)


def approve(organization):
    orgs.review(organization, "approved", None)


def written_on(row, days_ago, worked_before=1):
    """Make a note look as if it was written `days_ago` days ago, for hours worked the day before that."""
    day = timezone.now() - timedelta(days=days_ago)
    SelfReportedHours.objects.filter(pk=row.pk).update(
        created_at=day, worked_on=day.date() - timedelta(days=worked_before)
    )
    row.refresh_from_db()
    return row


def team_member(organization):
    return Membership.objects.get(org=organization, role="owner").user


# --- Approving a claim ------------------------------------------------------------------------------


def test_approving_a_claim_sends_each_ticked_note_once(pending_org, volunteer, second_volunteer):
    mine = [note(volunteer, 60), note(volunteer, 90, yesterday() - timedelta(days=1))]
    theirs = note(second_volunteer, 120)
    kept = note(volunteer, 45, yesterday() - timedelta(days=2), tick=False)
    claim_for(pending_org)
    assert HourEntry.objects.count() == 0  # a waiting claim sends nothing
    approve(pending_org)
    entries = HourEntry.objects.order_by("minutes")
    assert [(e.user, e.org, e.minutes, e.status) for e in entries] == [
        (volunteer, pending_org, 60, "pending"),
        (volunteer, pending_org, 90, "pending"),
        (second_volunteer, pending_org, 120, "pending"),
    ]
    assert {e.noted_on for e in entries} == {timezone.now().date()}
    assert entries[0].trail.get().note == "Noted before the nonprofit joined."
    for row in [*mine, theirs]:
        row.refresh_from_db()
        assert row.status == "sent" and row.entry in entries
    kept.refresh_from_db()
    assert kept.status == "reported" and kept.entry is None  # unticked: the volunteer sends it


def test_approving_a_claim_twice_sends_each_note_once(pending_org, volunteer):
    note(volunteer, 60)
    note(volunteer, 90, yesterday() - timedelta(days=1))
    claim_for(pending_org)
    approve(pending_org)
    approve(pending_org)
    assert selfreport.send_for_claim(pending_org) == (0, 0)  # a retry of the send itself
    assert HourEntry.objects.count() == 2
    assert SelfReportedHours.objects.filter(status="sent").count() == 2


def test_one_note_cannot_be_sent_twice_by_any_route(pending_org, volunteer):
    row = note(volunteer)
    claim_for(pending_org)
    approve(pending_org)
    for send in (selfreport._send, lambda r: selfreport.send(volunteer, r)):
        with pytest.raises(RuleError, match="unsent"):
            send(row)
    assert HourEntry.objects.count() == 1


def test_approving_one_nonprofit_sends_only_the_notes_at_its_own_number(
    pending_org, volunteer, second_volunteer
):
    row = note(volunteer)
    claim_for(pending_org, "990000002")  # another register number
    approve(pending_org)
    row.refresh_from_db()
    assert row.status == "reported" and HourEntry.objects.count() == 0
    assert selfreport.send_for_claim(pending_org) == (0, 0)


def test_a_rejected_claim_sends_nothing_and_a_later_approval_does(pending_org, volunteer):
    row = note(volunteer)
    claim_for(pending_org)
    orgs.review(pending_org, "rejected", None, "Please add a website.")
    row.refresh_from_db()
    assert row.status == "reported" and HourEntry.objects.count() == 0
    approve(pending_org)
    assert HourEntry.objects.count() == 1


def test_a_business_or_an_organization_with_no_number_sends_nothing(org, other_org, volunteer):
    note(volunteer)
    assert selfreport.send_for_claim(org) == (0, 0)  # no register number given
    assert selfreport.send_for_claim(other_org) == (0, 0)  # a business
    assert HourEntry.objects.count() == 0


def test_a_failing_listener_never_undoes_the_approval(pending_org, volunteer, monkeypatch, caplog):
    note(volunteer)
    claim_for(pending_org)

    def broken(org):
        raise RuntimeError("the send broke")

    monkeypatch.setattr(selfreport, "send_for_claim", broken)
    approve(pending_org)
    pending_org.refresh_from_db()
    assert pending_org.status == "approved" and "approval listener" in caplog.text
    monkeypatch.undo()
    assert selfreport.send_for_claim(pending_org) == (1, 0)  # the note was still waiting


def test_the_admin_approve_action_sends(client, pending_org, volunteer, django_user_model):
    note(volunteer)
    claim_for(pending_org)
    boss = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(boss)
    client.post(
        reverse("admin:orgs_organization_changelist"),
        {"action": "approve", "_selected_action": [pending_org.pk]},
    )
    assert HourEntry.objects.count() == 1


def test_approving_on_the_admin_edit_form_sends(client, pending_org, volunteer, django_user_model):
    note(volunteer)
    claim_for(pending_org)
    boss = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(boss)
    form = {
        "kind": "nonprofit", "name": pending_org.name, "summary": "", "description": "",
        "country": "US", "city": "", "website": "", "status": "approved", "status_note": "",
        "memberships-TOTAL_FORMS": "0", "memberships-INITIAL_FORMS": "0",
        "documents-TOTAL_FORMS": "0", "documents-INITIAL_FORMS": "0",
    }  # fmt: skip
    client.post(reverse("admin:orgs_organization_change", args=[pending_org.pk]), form)
    assert HourEntry.objects.count() == 1


# --- The 60 days run from the day the note was written ---------------------------------------------


def test_a_note_written_on_day_10_and_sent_on_day_400_reaches_the_queue(pending_org, volunteer):
    row = written_on(note(volunteer), days_ago=390)  # day 10 of 400
    claim_for(pending_org)
    approve(pending_org)
    entry = HourEntry.objects.get()
    with pytest.raises(RuleError, match="older than"):  # by hand today the same hours are refused
        log_hours(volunteer, pending_org, worked_on=row.worked_on)
    assert entry.worked_on == row.worked_on and entry.status == "pending"
    assert (timezone.now().date() - entry.worked_on).days > 380
    assert entry.noted_on == row.created_at.date()
    assert entry in services.queue(pending_org)[1] + services.queue(pending_org)[0]


def test_a_note_older_than_60_days_when_it_was_written_still_cannot_be_sent(pending_org, volunteer):
    row = written_on(note(volunteer), days_ago=10, worked_before=70)  # 70 days before its own day
    claim_for(pending_org)
    approve(pending_org)
    assert HourEntry.objects.count() == 0
    held = selfreport.of_user(volunteer)[0].held
    assert "older than 60 days" in held and row.status == "reported"


# --- Limits that still apply leave the note waiting, with a message ---------------------------------


def test_a_limit_that_still_applies_leaves_the_note_waiting_with_a_message(
    client, pending_org, volunteer, monkeypatch
):
    monkeypatch.setattr(services, "MAX_PENDING_PER_ORG", 1)
    first = note(volunteer, 60)
    second = note(volunteer, 90, yesterday() - timedelta(days=1))
    claim_for(pending_org)
    approve(pending_org)
    first.refresh_from_db(), second.refresh_from_db()
    assert (first.status, second.status) == ("reported", "sent")  # the older hours go first
    waiting = first
    client.force_login(volunteer)
    page = client.get(reverse("hours:mine")).content.decode()
    assert "has joined, but these hours are still waiting here" in page
    assert "Too many of your hours are waiting" in page and "Send for verification" not in page
    entry = HourEntry.objects.get()  # the team decides the first one: the limit clears
    services.decide(member_of(pending_org, team_member(pending_org)), entry, "verified")
    page = client.get(reverse("hours:mine")).content.decode()
    assert "Too many of your hours" not in page and "Send for verification" in page
    client.post(reverse("hours:send_noted", kwargs={"pk": waiting.pk}))
    assert HourEntry.objects.count() == 2


def test_the_day_limit_counts_across_nonprofits_and_holds_a_note(
    pending_org, other_org, org, volunteer
):
    log_hours(volunteer, org, minutes=600)  # ten hours at another nonprofit, yesterday
    row = note(volunteer, 360)  # fits when it is noted (16 h in all)...
    log_hours(volunteer, org, minutes=60, description="More")  # ...and no longer when it is sent
    claim_for(pending_org)
    approve(pending_org)
    assert HourEntry.objects.filter(org=pending_org).count() == 0
    assert "A day has room" in selfreport.of_user(volunteer)[0].held
    assert SelfReportedHours.objects.get(pk=row.pk).status == "reported"


# --- What the team sees ------------------------------------------------------------------------------


def test_the_queue_and_the_review_page_say_when_the_hours_were_noted(
    client, pending_org, volunteer, second_volunteer
):
    row = written_on(note(volunteer, 60), days_ago=20)
    claim_for(pending_org)
    approve(pending_org)
    by_hand = log_hours(second_volunteer, pending_org, minutes=30)
    client.force_login(team_member(pending_org))
    queue = client.get(reverse("hours:queue", kwargs={"org": pending_org.slug})).content.decode()
    day = row.created_at.date()
    assert queue.count("Noted on") == 1 and f"Noted on <bdi>{date_format(day)}</bdi>" in queue
    noted = HourEntry.objects.exclude(pk=by_hand.pk).get()
    review = client.get(
        reverse("hours:review", kwargs={"org": pending_org.slug, "pk": noted.pk})
    ).content.decode()
    assert "before this nonprofit joined" in review
    plain = client.get(
        reverse("hours:review", kwargs={"org": pending_org.slug, "pk": by_hand.pk})
    ).content.decode()
    assert "Noted on" not in plain
    assert noted.noted_on == day


def test_other_people_cannot_see_the_entry_or_send_the_note(
    client, pending_org, volunteer, second_volunteer, stranger
):
    note(volunteer)
    theirs = note(second_volunteer, 30, tick=False)  # left for them to send
    claim_for(pending_org)
    approve(pending_org)
    entry = HourEntry.objects.get()
    client.force_login(stranger)  # the owner of another organization
    review = reverse("hours:review", kwargs={"org": pending_org.slug, "pk": entry.pk})
    assert client.get(review).status_code == 404
    client.force_login(volunteer)  # another volunteer
    assert client.post(reverse("hours:send_noted", kwargs={"pk": theirs.pk})).status_code == 404
    with pytest.raises(RuleError, match="not your hours"):
        selfreport.send(volunteer, theirs)
    theirs.refresh_from_db()
    assert theirs.status == "reported" and HourEntry.objects.count() == 1
