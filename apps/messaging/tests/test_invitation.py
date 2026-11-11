"""Messaging follow-ups (slice B): the invitation email to an unclaimed nonprofit's public contact address, once, within the day's email ceiling."""

from dataclasses import replace

import pytest
from django.core import mail

from apps.messaging import config, queue, services
from apps.messaging.models import NonprofitInvite, QueuedMessage
from apps.notify.models import EmailDay

from .conftest import US_NUMBER, as_member, claim, limits, publish_address

pytestmark = pytest.mark.django_db


def listed():
    from django.urls import reverse  # noqa: PLC0415

    return reverse("orgs:listed", kwargs={"country": "US", "number": US_NUMBER})


def write_url():
    from django.urls import reverse  # noqa: PLC0415

    return reverse("messaging:compose_nonprofit", kwargs={"country": "US", "number": US_NUMBER})


def say(client, text):
    return client.post(write_url(), {"body": text, "action": "send"})


# --- The invitation email -------------------------------------------------------------------


def waiting_for(ann, body="Do you need help?"):
    services.queue_for_nonprofit(ann, "US", US_NUMBER, "Example Food Bank Inc", body, "US")


def test_the_invitation_goes_once_to_the_public_address_and_holds_no_message_text(
    on, registry, ann
):
    publish_address()
    waiting_for(ann, "A private question")
    assert queue.invite("US", US_NUMBER) == "sent"
    assert queue.invite("US", US_NUMBER) == "already"
    assert queue.invite_all() == {"already": 1}
    (sent,) = mail.outbox
    assert sent.to == ["hello@example.org"]
    text = sent.subject + sent.body
    assert "private question" not in text and ann.email not in text and "Ann" not in text
    assert listed() in sent.body and "1 volunteer has written" in sent.body
    assert NonprofitInvite.objects.get().state == "sent"


def test_no_invitation_without_an_address_a_waiting_message_or_for_a_claimed_nonprofit(
    on, registry, ann, bob
):
    assert queue.invite("US", US_NUMBER) == "nothing"
    waiting_for(ann)
    assert queue.invite("US", US_NUMBER) == "no_address"
    publish_address()
    claim(bob, approve=False)
    assert (
        queue.invite("US", US_NUMBER) == "claimed"
    )  # a claim waits for review: the page is no longer unclaimed
    assert not NonprofitInvite.objects.exists()


def test_a_hidden_or_invalid_public_address_is_never_used(on, registry, ann):
    waiting_for(ann)
    row = publish_address(email="not an address")
    assert queue.invite("US", US_NUMBER) == "no_address"
    row.email, row.hidden = "hello@example.org", True
    row.save()
    assert queue.invite("US", US_NUMBER) == "no_address" and not mail.outbox


def test_the_days_email_ceiling_stops_invitations_and_a_later_run_sends_them(
    monkeypatch, registry, ann
):
    from apps.notify import mail as notify_mail  # noqa: PLC0415

    limits(monkeypatch)
    publish_address()
    waiting_for(ann)
    EmailDay.objects.create(day=notify_mail.today(), sent=notify_mail.limits().emails_per_day)
    assert queue.invite_all() == {"over_ceiling": 1}
    assert not mail.outbox and not NonprofitInvite.objects.exists()
    EmailDay.objects.all().delete()  # the next day
    assert queue.invite_all() == {"sent": 1}
    assert len(mail.outbox) == 1


def test_a_queued_message_invites_straight_away_and_a_refused_send_loses_nothing(
    client, on, registry, ann, monkeypatch
):
    from django.core.mail import EmailMessage  # noqa: PLC0415

    publish_address()
    as_member(client, ann)
    monkeypatch.setattr(
        EmailMessage, "send", lambda self, **kw: (_ for _ in ()).throw(OSError("down"))
    )
    assert say(client, "still queued").status_code == 302
    assert QueuedMessage.objects.count() == 1 and not NonprofitInvite.objects.exists()
    monkeypatch.undo()
    assert queue.invite("US", US_NUMBER) == "sent"


def test_the_command_does_nothing_while_off(on, monkeypatch, registry, ann, capsys):
    from django.core.management import call_command  # noqa: PLC0415

    publish_address()
    waiting_for(ann)
    monkeypatch.undo()
    config.settings.cache_clear()
    monkeypatch.setattr(
        config, "settings", lambda: replace(config.Settings(), enabled=False)
    )  # off again
    call_command("invite_nonprofits")
    assert "messaging is off" in capsys.readouterr().out and not mail.outbox
