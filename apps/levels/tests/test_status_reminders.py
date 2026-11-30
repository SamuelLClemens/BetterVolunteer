"""Tests for the status reminders (S2): the timeline of docs/VISION.md section 3 with fixed dates, the notice windows, once only, one a month, the switch and the opt-out."""

from datetime import date, timedelta

import pytest
from django.core import mail as outbox
from django.core.management import call_command
from django.utils import timezone

from apps.hours.models import HourEntry
from apps.hours.tests.conftest import org, us_registry, volunteer  # noqa: F401
from apps.levels import reminders, status
from apps.notify.models import EmailOptOut, Notice
from apps.notify.statuskinds import STATUS_ACTIVE, STATUS_FRUIT

CFG = status.config()


def hours(*pairs):
    return [(date(*day), minutes) for day, minutes in pairs]


def test_data_agrees_with_the_active_rule():
    from apps.levels import services

    assert CFG.active_minutes == services.ACTIVE_HOURS * 60
    assert CFG.window_days == services.ACTIVE_WINDOW_DAYS


def test_active_runs_to_a_year_after_the_hour_that_makes_eight():
    assert status.active_until(hours(((2027, 6, 1), 480))) == date(2027, 6, 1) + timedelta(days=365)
    assert status.active_until(hours(((2027, 6, 1), 479))) is None
    two = hours(((2027, 1, 10), 300), ((2027, 3, 1), 180))
    assert status.active_until(two) == date(2027, 1, 10) + timedelta(
        days=365
    )  # the older day leaves first


def test_apple_member_keeps_it_six_months_then_has_no_fruit():
    line = status.timeline(hours(((2027, 6, 1), 480)))
    assert (line.level, line.active_end, line.safe_until) == (
        1,
        date(2028, 6, 1),
        date(2028, 12, 1),
    )
    assert line.steps == ((date(2028, 12, 1), 0),)


def test_mango_member_timeline_t2():
    line = status.timeline(hours(((2028, 3, 1), 690 * 60)))
    assert line.level > 1
    assert line.active_end == date(2029, 3, 2)
    assert line.safe_until == date(2031, 3, 2)  # "Your Mango is safe until March 2031"
    drops = dict(line.steps)
    assert min(drops) > line.safe_until
    assert max(drops) <= date(2033, 3, 1)  # no fruit by March 2033
    assert line.steps[-1][1] == 0
    levels = [to for _, to in line.steps]
    assert levels == sorted(levels, reverse=True)


def test_need_counts_hours_still_inside_the_window():
    # 6 h long ago and 3 h recently: Active until the older day leaves; at that point only the recent 3 h remain
    line = status.timeline(hours(((2027, 1, 1), 360), ((2027, 3, 1), 120)))
    assert line.active_until == date(2027, 1, 1) + timedelta(days=365)
    assert line.need_minutes == 360  # 480 less the 120 min inside the window ending at active_end


def _line(minutes=480, day=(2027, 6, 1)):
    return status.timeline(hours((day, minutes)))


def test_active_ending_notice_window():
    line = _line()
    assert reminders.due(line, line.active_end - timedelta(days=31)) == []
    soon = reminders.due(line, line.active_end - timedelta(days=30))
    assert [(k, f["event"]) for _, k, _, f in soon] == [(STATUS_ACTIVE, "soon")]
    assert soon[0][3]["need"] == 8
    ended = reminders.due(line, line.active_end)
    assert [(k, f["event"]) for _, k, _, f in ended][0] == (STATUS_ACTIVE, "ended")


def test_nothing_before_effective_from():
    cfg = status.config()
    line = _line(day=(2025, 1, 1))  # fruit fade would be in 2026, before 2027-07-01
    for offset in range(0, 800):
        today = line.active_end + timedelta(days=offset)
        assert all(k == STATUS_ACTIVE for _, k, _, _ in reminders.due(line, today, cfg))


def test_fade_notices_at_six_months_and_one_month():
    line = status.timeline(hours(((2027, 6, 1), 690 * 60)))
    six = reminders.due(line, status.add_months(line.safe_until, -6))
    assert any(k == STATUS_FRUIT and f["event"] == "fade" for _, k, _, f in six)
    month = reminders.due(line, status.add_months(line.safe_until, -1) + timedelta(days=2))
    assert [key for _, _, key, _ in month if key.startswith("fade")] == [
        f"fade-{line.safe_until}-1m"
    ]


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(status, "config", lambda: _with(enabled=True))
    return None


def _with(**changes):
    from dataclasses import replace

    return replace(CFG, **changes)


@pytest.fixture
def member(volunteer, org, us_registry):  # noqa: F811
    HourEntry.objects.create(
        user=volunteer,
        org=org,
        worked_on=date(2027, 6, 1),
        minutes=480,
        status="verified",
        decided_at=timezone.now(),
    )
    return volunteer


def test_the_switch_is_off(member):
    assert call_command("remind_status") is None
    assert Notice.objects.filter(kind=STATUS_ACTIVE).count() == 0
    assert reminders.run(date(2028, 5, 15)) == (0, 0)


def test_twice_sends_once_and_in_app_stays_when_opted_out(
    member, on, django_capture_on_commit_callbacks
):
    EmailOptOut.objects.create(user=member, kind=STATUS_ACTIVE)
    day = date(2028, 5, 15)  # inside the 30 days before 2028-06-01
    with django_capture_on_commit_callbacks(execute=True):
        assert reminders.run(day) == (1, 1)
        assert reminders.run(day) == (1, 0)
    notice = Notice.objects.get(user=member)
    assert (notice.kind, notice.email) == (STATUS_ACTIVE, "opted_out")
    assert outbox.outbox == []


def test_email_goes_when_not_opted_out(member, on, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        reminders.run(date(2028, 5, 15))
    assert len(outbox.outbox) == 1
    assert "2028" in outbox.outbox[0].body


def test_at_most_one_a_month(member, on):
    reminders.run(date(2028, 5, 15))
    assert Notice.objects.filter(user=member).count() == 1
    assert reminders.run(date(2028, 6, 2)) == (1, 0)  # "ended" is due but the month has not passed
    assert Notice.objects.filter(user=member).count() == 1


def test_a_member_who_returns_has_no_reminder(member, org, on):  # noqa: F811
    HourEntry.objects.create(
        user=member,
        org=org,
        worked_on=date(2028, 5, 1),
        minutes=480,
        status="verified",
        decided_at=timezone.now(),
    )
    assert reminders.run(date(2028, 5, 15)) == (1, 0)


def test_only_verified_hours_count(volunteer, org, on, us_registry):  # noqa: F811
    HourEntry.objects.create(
        user=volunteer, org=org, worked_on=date(2027, 6, 1), minutes=480, status="pending"
    )
    assert reminders.run(date(2028, 5, 15)) == (0, 0)
