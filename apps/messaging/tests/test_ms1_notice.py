"""MS1, the email notice of a new message: a member gets at most one notice email each UTC day, within the day's ceiling and the member's email choice; a held message makes no notice; the email names no sender and carries no words."""

import pytest

from apps.messaging import hiding, notices, services
from apps.messaging.models import Block
from apps.notify import kinds, mail
from apps.notify.limits import Limits
from apps.notify.models import EmailDay, EmailOptOut, Notice

from .conftest import handle, member


def notes_for(user):
    return Notice.objects.filter(user=user, kind=kinds.MESSAGE_RECEIVED)


@pytest.mark.django_db
def test_three_messages_in_a_day_make_one_notice_and_one_email(
    ann, bob, django_user_model, on, django_capture_on_commit_callbacks, mailoutbox
):
    cy = member(django_user_model, "cy")
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "one", "US")
        services.send(ann, handle(bob), "two", "US")
        services.send(cy, handle(bob), "three", "US")

    assert notes_for(bob).count() == 1
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == [bob.email]
    assert EmailDay.objects.get(day=mail.today()).sent == 1


@pytest.mark.django_db
def test_the_next_day_brings_one_more_email(
    ann, bob, on, monkeypatch, django_capture_on_commit_callbacks, mailoutbox
):
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "today", "US")
    monkeypatch.setattr(notices, "today", lambda: "2099-01-01")
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "tomorrow", "US")

    assert notes_for(bob).count() == 2
    assert len(mailoutbox) == 2


@pytest.mark.django_db
def test_the_day_ceiling_keeps_the_email_back_and_not_the_message(
    ann, bob, on, monkeypatch, django_capture_on_commit_callbacks, mailoutbox
):
    monkeypatch.setattr(mail, "limits", lambda: Limits(0, 100, 50))
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "held by the ceiling", "US")

    assert notes_for(bob).get().email == "over_ceiling"
    assert mailoutbox == []
    assert EmailDay.objects.get(day=mail.today()).skipped == 1
    assert services.unread_count(bob, "US") == 1  # the message itself still arrives in the inbox


@pytest.mark.django_db
def test_a_member_who_turned_the_kind_off_gets_the_notice_not_the_email(
    ann, bob, on, django_capture_on_commit_callbacks, mailoutbox
):
    EmailOptOut.objects.create(user=bob, kind=kinds.MESSAGE_RECEIVED)
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "quiet", "US")

    assert notes_for(bob).get().email == "opted_out"
    assert mailoutbox == []
    assert services.unread_count(bob, "US") == 1


@pytest.mark.django_db
def test_a_blocked_or_hidden_sender_makes_no_notice_and_no_email(
    ann, bob, django_user_model, on, django_capture_on_commit_callbacks, mailoutbox
):
    Block.objects.create(blocker=bob, blocked=ann)
    cy = member(django_user_model, "cy")
    hiding.hide(cy, staff=None)
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "blocked", "US")
        services.send(cy, handle(bob), "hidden", "US")

    assert notes_for(bob).count() == 0
    assert mailoutbox == []


@pytest.mark.django_db
def test_the_notice_and_its_email_name_no_sender_and_no_words(
    ann, bob, on, django_capture_on_commit_callbacks, mailoutbox
):
    with django_capture_on_commit_callbacks(execute=True):
        services.send(ann, handle(bob), "SECRET-WORDS-7731", "US")

    assert notes_for(bob).get().facts == {}
    sent = mailoutbox[0]
    assert "New message" in sent.subject
    assert "SECRET-WORDS-7731" not in sent.subject + sent.body
    assert "Ann" not in sent.subject + sent.body
