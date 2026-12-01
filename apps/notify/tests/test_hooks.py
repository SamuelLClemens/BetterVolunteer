"""Notice tests, the hours rules: a decision makes an in-app notice and, when allowed, one email that carries no more than needed; a member's choice and the day's ceiling keep the email back and never the notice."""

from datetime import timedelta

import pytest
from django.core import mail as outbox_mail

from apps.hours import edits, selfreport
from apps.hours.models import HourEntry
from apps.hours.tests.conftest import claim_for, log_hours, yesterday
from apps.notify import kinds, mail
from apps.notify import services as notices
from apps.notify.models import EmailDay, EmailOptOut, Notice, Recipient
from apps.orgs import services as orgs

pytestmark = pytest.mark.usefixtures("us_registry")


def test_a_verification_makes_a_notice_and_one_email(org, volunteer, decide):
    entry = log_hours_for(volunteer, org, 150)
    decide(entry)
    notice = Notice.objects.get(user=volunteer)
    assert (notice.kind, notice.email, notice.read_at) == ("hours_decided", "sent", None)
    assert notice.facts == {
        "entry": entry.pk,
        "org": org.name,
        "minutes": 150,
        "worked_on": yesterday().isoformat(),
        "verdict": "verified",
    }
    assert len(outbox_mail.outbox) == 1
    message = outbox_mail.outbox[0]
    assert message.to == [volunteer.email]
    assert "verified" in message.subject and org.name in message.subject
    assert "2 h 30 min" in message.body
    assert f"/en/hours/{entry.pk}/" in message.body
    assert "/en/settings/notices/" in message.body  # the one-click way to the choices
    day = EmailDay.objects.get()
    assert (day.sent, day.skipped, day.failed) == (1, 0, 0)


def test_an_email_names_nobody_else_and_never_a_note(org, volunteer, coordinator, decide):
    entry = log_hours_for(volunteer, org, 60, description="Packed Mr Quincy's private boxes")
    decide(entry, "declined", note="Quincy was not on the roster")
    message = outbox_mail.outbox[0]
    notice = Notice.objects.get()
    everything = " ".join([message.subject, message.body, str(notice.facts)])
    for secret in (
        coordinator.email,
        coordinator.display_name,
        "Quincy",
        "roster",
        "private boxes",
    ):
        assert secret not in everything
    assert "declined" in message.subject


def test_a_member_who_turned_the_kind_off_still_gets_the_notice(org, volunteer, decide):
    notices.save_choices(volunteer, set())
    decide(log_hours_for(volunteer, org))
    assert Notice.objects.get().email == "opted_out"
    assert outbox_mail.outbox == []
    assert EmailDay.objects.count() == 0  # nothing was sent, so nothing counts


def test_turning_one_kind_off_leaves_the_others_on(volunteer):
    notices.save_choices(volunteer, {"hours_decided", "notes_sent"})
    assert set(EmailOptOut.objects.values_list("kind", flat=True)) == {
        "correction_decided",
        "day_message",
        "day_reminder",
        "days_open",
        "message_received",
        "role_update",
        "role_skill",
        "response_nudge",
        "find_digest",
        "connection_asked",
        "spot_opened",
        "day_confirm",
        "impact_digest",
        "next_day",
        "status_active",
        "status_fruit",
    }
    assert [(kind.slug, on) for kind, on in notices.choices(volunteer)] == [
        ("hours_decided", True),
        ("correction_decided", False),
        ("notes_sent", True),
        ("day_message", False),
        ("day_reminder", False),
        ("days_open", False),
        ("message_received", False),
        ("role_update", False),
        ("role_skill", False),
        ("find_digest", False),
        ("connection_asked", False),
        ("status_active", False),
        ("status_fruit", False),
        ("impact_digest", False),
        ("next_day", False),
        ("response_nudge", False),
        ("spot_opened", False),
        ("day_confirm", False),
    ]


def test_over_the_ceiling_the_notice_stays_and_the_email_is_skipped_once(
    org, volunteer, second_volunteer, decide, ceiling
):
    ceiling(1)
    first = log_hours_for(volunteer, org)
    second = log_hours_for(second_volunteer, org)
    decide(first)
    decide(second)
    states = dict(Notice.objects.values_list("user__email", "email"))
    assert states == {volunteer.email: "sent", second_volunteer.email: "over_ceiling"}
    assert Notice.objects.count() == 2  # the second member still has the notice in the app
    assert len(outbox_mail.outbox) == 1
    mail.deliver(Notice.objects.get(user=second_volunteer).pk)  # no retry gets past the ceiling
    assert len(outbox_mail.outbox) == 1
    day = EmailDay.objects.get()
    assert (day.sent, day.skipped) == (1, 1)


def test_a_ceiling_of_zero_sends_no_notice_email(org, volunteer, decide, ceiling):
    ceiling(0)
    decide(log_hours_for(volunteer, org))
    assert outbox_mail.outbox == [] and Notice.objects.get().email == "over_ceiling"


def test_a_refused_email_is_not_counted_and_not_retried(org, volunteer, decide, monkeypatch):
    def refuse(self, *args, **kwargs):
        raise OSError("mail server down")

    monkeypatch.setattr(outbox_mail.EmailMessage, "send", refuse)
    decide(log_hours_for(volunteer, org))
    assert Notice.objects.get().email == "failed"
    day = EmailDay.objects.get()
    assert (day.sent, day.failed) == (0, 1)


def test_the_decision_stands_when_the_notice_cannot_be_made(org, volunteer, decide, monkeypatch):
    monkeypatch.setattr(Notice.objects, "create", lambda **kw: (_ for _ in ()).throw(OSError("db")))
    entry = decide(log_hours_for(volunteer, org))
    assert entry.status == "verified" and Notice.objects.count() == 0


def test_sign_in_emails_never_pass_through_the_cap(client, volunteer, ceiling):
    ceiling(0)
    client.post("/en/login/", {"email": volunteer.email})
    assert len(outbox_mail.outbox) == 1 and "sign in" in outbox_mail.outbox[0].body.lower()
    assert EmailDay.objects.count() == 0


def test_the_email_is_written_in_the_language_the_member_last_used(org, volunteer, decide):
    Recipient.objects.create(user=volunteer, language="he")
    decide(log_hours_for(volunteer, org))
    assert "/he/hours/" in outbox_mail.outbox[0].body
    assert mail.language_of(volunteer.pk) == "he"
    Recipient.objects.filter(user=volunteer).update(language="xx")
    assert mail.language_of(volunteer.pk) == "en"  # a language the site no longer offers


def test_a_decided_correction_has_its_own_kind(org, volunteer, decide):
    entry = decide(log_hours_for(volunteer, org, 180))
    new = edits.ask_to_correct(volunteer, entry, yesterday(), 240, "Packed boxes")
    decide(new)
    notice = Notice.objects.get(kind="correction_decided")
    assert notice.facts["verdict"] == "verified" and notice.facts["minutes"] == 240
    assert Notice.objects.filter(kind="hours_decided").count() == 1
    assert "correction" in outbox_mail.outbox[-1].subject


def test_a_notice_of_the_same_key_is_made_once(volunteer):
    one = notices.send(volunteer.pk, "notes_sent", key="claim:1", org="A", count=1, minutes=60)
    again = notices.send(volunteer.pk, "notes_sent", key="claim:1", org="A", count=1, minutes=60)
    assert one is not None and again is None and Notice.objects.count() == 1


def test_an_unknown_kind_is_refused_and_a_kind_registers_once(volunteer):
    with pytest.raises(ValueError, match="unknown"):
        notices.send(volunteer.pk, "no_such_kind")
    with pytest.raises(ValueError, match="already registered"):
        kinds.register(kinds.get("notes_sent"))


def test_a_later_slice_adds_a_kind_without_a_schema_change(volunteer, monkeypatch):
    monkeypatch.setattr(kinds, "_kinds", dict(kinds._kinds))
    kinds.register(
        kinds.Kind(
            "status_reminder",
            "Status reminder",
            "When your status is about to end.",
            lambda facts: kinds.Written(
                "Keep your Mango", "8 hours before 1 March.", ("hours:mine", {})
            ),
        )
    )
    notice = notices.send(volunteer.pk, "status_reminder", key="2027-03")
    assert notice.email == "queued" and notices.show(notice).title == "Keep your Mango"


def test_noted_hours_sent_on_approval_make_one_notice_each(
    pending_org, volunteer, second_volunteer
):
    mine = [
        selfreport.report(volunteer, "US", FOOD_BANK, yesterday(), 60, "Sorted", True),
        selfreport.report(
            volunteer, "US", FOOD_BANK, yesterday() - timedelta(days=1), 90, "Sorted", True
        ),
    ]
    selfreport.report(second_volunteer, "US", FOOD_BANK, yesterday(), 120, "Sorted", True)
    claim_for(pending_org)
    assert len(mine) == 2 and Notice.objects.count() == 0
    orgs.review(pending_org, "approved", None)
    notice = Notice.objects.get(user=volunteer)
    assert notice.kind == "notes_sent"
    assert notice.facts == {"org": pending_org.name, "count": 2, "minutes": 150}
    assert Notice.objects.get(user=second_volunteer).facts["count"] == 1
    orgs.review(pending_org, "approved", None)  # a second approval changes nothing
    assert Notice.objects.count() == 2
    assert HourEntry.objects.count() == 3


def log_hours_for(user, organization, minutes=60, description="Packed boxes"):
    return log_hours(user, organization, minutes=minutes, description=description)


FOOD_BANK = "990000001"
