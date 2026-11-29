"""The day chat window (SO2): it opens 48 hours before the day starts, posting stops when the day ends, it stays readable for 72 hours after the end and then it closes, and its messages are deleted 30 days after that. Every boundary is tested one second on each side, on the pinned clock, and through the rules that use it. The owner chose this timeline on 2026-11-29."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command

from apps.belonging import chat, config
from apps.belonging.models import ChatMessage, ChatReport
from apps.orgs.services import RuleError

from .conftest import join_day, make_day

pytestmark = pytest.mark.django_db
SECOND = timedelta(seconds=1)


def test_the_numbers_are_the_owners(chat_on):
    assert config.opens_hours_before() == 48 and config.read_only_hours_after() == 72
    assert config.keep_days() == 30


def test_the_chat_opens_forty_eight_hours_before_the_day_starts(day):
    opens = day.starts_at - timedelta(hours=48)
    assert chat.window(day, opens - SECOND).state == chat.EARLY
    assert chat.window(day, opens).state == chat.OPEN
    assert chat.window(day, opens).opens_at == opens


def test_posting_stops_when_the_day_ends(day):
    assert chat.window(day, day.ends_at - SECOND).state == chat.OPEN
    assert chat.window(day, day.ends_at).state == chat.READ_ONLY


def test_the_chat_closes_seventy_two_hours_after_the_day_ends(day):
    closes = day.ends_at + timedelta(hours=72)
    assert chat.window(day, closes - SECOND).state == chat.READ_ONLY
    assert chat.window(day, closes).state == chat.CLOSED
    assert chat.window(day, closes).closes_at == closes


def test_posting_follows_the_window_on_each_side_of_every_boundary(chat_on, clock, day, volunteer):
    opens = day.starts_at - timedelta(hours=48)
    with pytest.raises(RuleError, match="has not opened yet"):
        chat.post(volunteer, day, "hello", now=opens - SECOND)
    assert chat.post(volunteer, day, "hello", now=opens).body == "hello"
    assert chat.post(volunteer, day, "still open", now=day.ends_at - SECOND)
    with pytest.raises(RuleError, match="read only"):
        chat.post(volunteer, day, "too late", now=day.ends_at)
    closes = day.ends_at + timedelta(hours=72)
    with pytest.raises(RuleError, match="read only"):
        chat.post(volunteer, day, "still too late", now=closes - SECOND)
    with pytest.raises(RuleError, match="has closed"):
        chat.post(volunteer, day, "way too late", now=closes)
    assert ChatMessage.objects.count() == 2


def test_reading_follows_the_window_too(chat_on, clock, day, volunteer):
    assert chat.state_for(volunteer, day, day.ends_at + timedelta(hours=71)).state == chat.READ_ONLY
    assert chat.state_for(volunteer, day, day.ends_at + timedelta(hours=73)).state == chat.CLOSED


def test_a_day_that_is_ongoing_cancelled_or_not_approved_has_no_chat(
    chat_on, clock, org, pending_org, volunteer
):
    for fields, home in (
        ({"ongoing": True}, org),
        ({"status": "cancelled"}, org),
        ({}, pending_org),
    ):
        other = make_day(home, **fields)
        join_day(other, volunteer)
        assert chat.state_for(volunteer, other) is None


def test_messages_are_deleted_thirty_days_after_the_chat_closes(chat_on, clock, org, volunteer):
    cutoff = timedelta(hours=72, days=30)
    old = make_day(
        org, starts_at=clock.now - cutoff - timedelta(hours=5), ends_at=clock.now - cutoff - SECOND
    )
    recent = make_day(org, starts_at=clock.now - cutoff, ends_at=clock.now - cutoff + SECOND)
    for day_ in (old, recent):
        ChatMessage.objects.create(event=day_, author=volunteer, body="hello")
    assert chat.purge() == 1
    assert list(ChatMessage.objects.values_list("event", flat=True)) == [recent.pk]


def test_a_message_with_an_open_report_stays_until_staff_settle_it(
    chat_on, clock, org, volunteer, second_volunteer
):
    old = make_day(
        org, starts_at=clock.now - timedelta(days=60), ends_at=clock.now - timedelta(days=59)
    )
    message = ChatMessage.objects.create(event=old, author=volunteer, body="hello")
    report = ChatReport.objects.create(reporter=second_volunteer, message=message, reason="unkind")
    assert chat.purge() == 0
    ChatReport.objects.filter(pk=report.pk).update(settled_at=clock.now, outcome="reviewed")
    assert chat.purge() == 1 and not ChatMessage.objects.exists()


def test_the_daily_job_purges_only_while_chat_is_on_and_prints_a_line_only_when_it_deleted(
    clock, org, volunteer, monkeypatch
):
    old = make_day(
        org, starts_at=clock.now - timedelta(days=60), ends_at=clock.now - timedelta(days=59)
    )
    ChatMessage.objects.create(event=old, author=volunteer, body="hello")
    out = StringIO()
    call_command("notify_openings", stdout=out)
    assert "chat" not in out.getvalue() and ChatMessage.objects.count() == 1  # chat is off
    monkeypatch.setattr(config, "chat_enabled", lambda: True)
    out = StringIO()
    call_command("notify_openings", stdout=out)
    assert "1 chat messages deleted" in out.getvalue() and not ChatMessage.objects.exists()
    out = StringIO()
    call_command("notify_openings", stdout=out)
    assert "chat" not in out.getvalue()


def test_the_command_reports_what_it_deleted(chat_on, clock, org, volunteer):
    old = make_day(
        org, starts_at=clock.now - timedelta(days=60), ends_at=clock.now - timedelta(days=59)
    )
    ChatMessage.objects.create(event=old, author=volunteer, body="hello")
    out = StringIO()
    call_command("purge_chat", stdout=out)
    assert out.getvalue().strip() == "1 chat messages deleted"
