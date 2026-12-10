"""Ceiling tests: the list sends while the day's shared email count (notices and list together) is under its ceiling, a new entry over it waits as pending, staff or the daily command send it later, and no sign-in email is ever delayed or counted."""

import pytest
from django.core import mail
from django.core.mail import EmailMessage
from django.core.management import call_command

from apps.accounts.tests.conftest import BORN
from apps.notify import mail as notices
from apps.notify.models import EmailDay
from apps.waitlist import config, services
from apps.waitlist.models import Entry

from .conftest import confirm_path, sent_today, sign_up


@pytest.mark.django_db
def test_entries_over_the_ceiling_wait_as_pending_and_the_page_answers_the_same(client, ceiling):
    ceiling(2)
    answers = [
        (r.status_code, r["Location"])
        for r in (sign_up(client, f"p{n}@example.com") for n in range(4))
    ]
    assert len(set(answers)) == 1
    assert len(mail.outbox) == 2 and sent_today() == 2
    waiting = Entry.objects.filter(confirm_sent_at__isnull=True)
    assert waiting.count() == 2 and not any(e.token_hash for e in waiting)
    assert EmailDay.objects.get().skipped == 0  # the notices' own "skipped" count is left alone


@pytest.mark.django_db
def test_the_list_never_takes_the_day_past_the_ceiling_notices_already_used(client, ceiling):
    ceiling(5)
    EmailDay.objects.create(day=notices.today(), sent=4)  # notices sent 4 today
    sign_up(client, "a@example.com")
    sign_up(client, "b@example.com")
    assert len(mail.outbox) == 1 and sent_today() == 5


@pytest.mark.django_db
def test_the_list_ceiling_is_never_above_the_notice_ceiling():
    assert config.ceiling() == min(config.settings().confirmations_per_day, 60)
    assert config.ceiling() <= 60


@pytest.mark.django_db
def test_the_send_action_sends_the_waiting_ones_up_to_the_new_days_ceiling(client, ceiling):
    ceiling(1)
    for n in range(3):
        sign_up(client, f"p{n}@example.com")
    assert len(mail.outbox) == 1
    EmailDay.objects.all().delete()  # the next UTC day
    assert services.send_pending() == (1, 1, 0)
    EmailDay.objects.all().delete()
    assert services.send_pending() == (1, 0, 0)
    assert len(mail.outbox) == 3 and not services.pending().exists()
    assert all(confirm_path(m) for m in mail.outbox)


@pytest.mark.django_db
def test_the_daily_command_purges_and_sends(client, ceiling, capsys):
    ceiling(1)
    sign_up(client, "a@example.com")
    sign_up(client, "b@example.com")
    EmailDay.objects.all().delete()
    call_command("waitlist_daily")
    assert "sent 1, still waiting 0" in capsys.readouterr().out and len(mail.outbox) == 2


@pytest.mark.django_db
def test_a_refused_send_is_given_back_and_the_page_still_answers_the_same(client, monkeypatch):
    sign_up(client, "ok@example.com")

    def refuse(self, fail_silently=False):
        raise OSError("the mail server refused this message")

    monkeypatch.setattr(EmailMessage, "send", refuse)
    response = sign_up(client, "bad@example.com")
    assert response.status_code == 302 and response["Location"] == "/en/waitlist/thanks/"
    day = EmailDay.objects.get()
    assert (day.sent, day.failed) == (1, 1)
    bad = Entry.objects.get(email="bad@example.com")
    assert bad.confirm_sent_at is None and bad.token_hash == ""  # stays pending for the next send


@pytest.mark.django_db
def test_a_sign_in_code_is_never_delayed_or_counted(client, ceiling, member, code_sent):
    ceiling(1)
    sign_up(client, "a@example.com")
    sign_up(client, "b@example.com")  # over the ceiling: pending
    before = sent_today()
    mail.outbox.clear()
    assert client.post("/en/login/", {"email": member.email}).status_code == 302
    assert len(mail.outbox) == 1 and code_sent()  # the code went out at once
    assert sent_today() == before  # sign-in emails are not in the count
    assert Entry.objects.filter(confirm_sent_at__isnull=True).count() == 1


@pytest.mark.django_db
def test_a_sign_up_code_for_an_invited_address_is_never_delayed(
    client, ceiling, invited, code_sent
):
    ceiling(1)
    sign_up(client, "a@example.com")
    sign_up(client, "b@example.com")
    mail.outbox.clear()
    client.post("/en/join/", {"email": invited, "door": "member", "confirm_age": "on", **BORN})
    assert len(mail.outbox) == 1 and code_sent()
