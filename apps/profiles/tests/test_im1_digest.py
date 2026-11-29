"""IM1: the monthly impact digest. At most one a month per member, inside the day's email ceiling and its own budget, with an opt-out; the switch is OFF until legal item 151b."""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.core import mail as outbox
from django.core.management import call_command

from apps.hours.models import HourEntry
from apps.notify import mail
from apps.notify.limits import Limits
from apps.notify.models import EmailDay, EmailOptOut, Notice
from apps.orgs.tests.conftest import make_user
from apps.profiles import digest
from apps.profiles.impactkind import IMPACT_DIGEST

NOV28 = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)  # every member's slot (1 to 28) has come
DEC28 = datetime(2026, 12, 28, 9, 0, tzinfo=UTC)


def member(model, name, org, last_month=120, lately=True, **fields):
    """A member with verified hours in October 2026 (`last_month` minutes) and, when `lately`, a verified day in November."""
    user = make_user(model, name)
    for key, value in fields.items():
        setattr(user, key, value)
    user.save()
    if last_month:
        HourEntry.objects.create(
            user=user, org=org, worked_on=date(2026, 10, 10), minutes=last_month,
            status="verified", decided_at=NOV28,
        )  # fmt: skip
    if lately:
        HourEntry.objects.create(
            user=user, org=org, worked_on=date(2026, 11, 10), minutes=60,
            status="verified", decided_at=NOV28,
        )  # fmt: skip
    return user


@pytest.fixture
def on(impact_switch):
    impact_switch(digest_enabled=True, digest_per_day=20, keep_free_emails=0)


@pytest.fixture
def run(django_capture_on_commit_callbacks):
    def send(now=NOV28):
        with django_capture_on_commit_callbacks(execute=True):
            return digest.send_due(now)

    return send


def ceiling(monkeypatch, number):
    limited = lambda: Limits(number, 100, 50)  # noqa: E731
    monkeypatch.setattr(mail, "limits", limited)
    monkeypatch.setattr(digest, "limits", limited)


def test_nothing_is_sent_while_the_switch_is_off(django_user_model, org, impact_switch, run):
    member(django_user_model, "vera", org)
    impact_switch(digest_enabled=False)
    assert run() == 0 and not Notice.objects.exists() and outbox.outbox == []


def test_a_due_member_gets_one_notice_and_one_email_with_their_own_figures(
    django_user_model, org, on, run
):
    vera = member(django_user_model, "vera", org)
    other = member(django_user_model, "walt", org, last_month=600)
    assert run() == 2
    notice = Notice.objects.get(user=vera)
    assert notice.kind == IMPACT_DIGEST and notice.key == "impact-2026-11"
    assert notice.facts["month"] == "2026-10" and notice.facts["minutes_month"] == 120
    sent = {message.to[0]: message for message in outbox.outbox}
    assert "Your impact in October 2026: 2 h verified" in sent[vera.email].subject
    assert other.display_name not in sent[vera.email].body and "10 h" not in sent[vera.email].body


def test_a_second_run_in_the_month_sends_nothing_more(django_user_model, org, on, run):
    member(django_user_model, "vera", org)
    assert run() == 1
    assert run() == 0 and run(NOV28 + timedelta(hours=5)) == 0
    assert Notice.objects.filter(kind=IMPACT_DIGEST).count() == 1 and len(outbox.outbox) == 1


def test_the_next_month_sends_one_more_a_year_digest_in_december(django_user_model, org, on, run):
    vera = member(django_user_model, "vera", org)
    run()
    Notice.objects.update(created_at=NOV28)
    assert run(DEC28) == 1
    december = Notice.objects.filter(user=vera, kind=IMPACT_DIGEST).latest("id")
    assert december.key == "impact-2026-12" and december.facts["year"] == 2026
    assert december.facts["minutes_year"] == 180
    assert "Your year in volunteering 2026" in outbox.outbox[-1].subject


def test_never_two_within_the_gap_even_across_a_month_end(django_user_model, org, on, run):
    vera = member(django_user_model, "vera", org)
    Notice.objects.create(
        user=vera, kind=IMPACT_DIGEST, key="impact-2026-11", facts={}, email="sent"
    )
    Notice.objects.update(created_at=DEC28 - timedelta(days=10))
    assert run(DEC28) == 0  # 10 days after the last: inside digest_gap_days (25)


def test_a_member_who_turned_the_email_off_gets_no_notice_and_no_email(
    django_user_model, org, on, run
):
    vera = member(django_user_model, "vera", org)
    EmailOptOut.objects.create(user=vera, kind=IMPACT_DIGEST)
    assert run() == 0 and not Notice.objects.exists() and outbox.outbox == []


def test_the_digest_stays_inside_the_ceiling_and_the_rest_wait_for_tomorrow(
    django_user_model, org, on, run, monkeypatch
):
    ceiling(monkeypatch, 3)
    people = [member(django_user_model, f"m{n}", org) for n in range(5)]
    assert run() == 3  # the ceiling of 3 is all the day has
    assert run() == 0
    assert len(outbox.outbox) == 3 == EmailDay.objects.get(day=mail.today()).sent
    tomorrow = mail.today() + timedelta(days=1)
    monkeypatch.setattr(mail, "today", lambda: tomorrow)  # a later day with room
    ceiling(monkeypatch, 10)
    while run():
        pass
    assert Notice.objects.filter(kind=IMPACT_DIGEST).count() == len(people)
    assert len({n.user_id for n in Notice.objects.filter(kind=IMPACT_DIGEST)}) == len(people)


def test_the_daily_number_holds_across_runs_the_same_day(
    django_user_model, org, impact_switch, run, monkeypatch
):
    impact_switch(digest_enabled=True, digest_per_day=2, keep_free_emails=0)
    ceiling(monkeypatch, 60)
    for n in range(5):
        member(django_user_model, f"m{n}", org)
    assert run() == 2
    assert run() == 0 and run() == 0  # a hand-started run adds nothing past the day's two
    assert Notice.objects.filter(kind=IMPACT_DIGEST).count() == 2


def test_the_last_emails_of_the_day_are_never_used_by_the_digest(
    django_user_model, org, impact_switch, run, monkeypatch
):
    impact_switch(digest_enabled=True, digest_per_day=20, keep_free_emails=30)
    ceiling(monkeypatch, 60)
    member(django_user_model, "vera", org)
    EmailDay.objects.create(day=mail.today(), sent=31)  # 29 left of 60: under the 30 kept free
    assert run() == 0 and not Notice.objects.exists()


def test_only_members_with_something_to_report_are_written_to(
    django_user_model, org, on, run, monkeypatch
):
    ok = member(django_user_model, "ok", org)
    member(django_user_model, "staff", org, is_staff=True)
    member(django_user_model, "closed", org, is_active=False)
    member(django_user_model, "noemail", org, email="")
    member(django_user_model, "idle", org, lately=False, last_month=0)  # no verified day lately
    member(django_user_model, "quiet", org, last_month=0)  # active, but nothing in October
    foreign = member(django_user_model, "abroad", org, country="IL")
    monkeypatch.setattr(digest.markets, "others", lambda: ("IL",))
    assert run() == 1
    assert list(Notice.objects.values_list("user_id", flat=True)) == [ok.pk]
    assert foreign.pk not in Notice.objects.values_list("user_id", flat=True)


def test_a_members_day_of_the_month_spreads_the_sending(django_user_model, org, on, run):
    people = [member(django_user_model, f"p{n}", org) for n in range(6)]
    early = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    run(early)
    due = {n.user_id for n in Notice.objects.all()}
    assert due == {p.pk for p in people if digest.slot(p.pk) <= 2}
    assert all(1 <= digest.slot(p.pk) <= 28 for p in people)


def test_the_facts_hold_only_figures_and_a_public_day_title(django_user_model, org, on, run):
    member(django_user_model, "vera", org)
    run()
    allowed = {
        "month",
        "minutes_month",
        "next_fruit",
        "hours_to_next",
        "views",
        "reached",
        "day_title",
    }
    assert set(Notice.objects.get().facts) <= allowed


def test_the_daily_job_runs_it(django_user_model, org, on, capsys):
    member(django_user_model, "vera", org)
    call_command("notify_openings")
    assert "impact digests" in capsys.readouterr().out


def test_the_email_gives_last_months_views_only_while_views_are_counted(
    django_user_model, org, impact_switch, run
):
    from apps.profiles.models import ViewDay  # noqa: PLC0415

    vera = member(django_user_model, "vera", org)
    ViewDay.objects.create(owner=vera, kind="profile", day=date(2026, 10, 5), count=7)
    ViewDay.objects.create(owner=vera, kind="profile", day=date(2026, 11, 3), count=9)
    impact_switch(digest_enabled=True, keep_free_emails=0, views_enabled=False)
    run()
    assert "views" not in Notice.objects.get().facts  # not counted, so not said
    Notice.objects.all().delete()
    impact_switch(digest_enabled=True, keep_free_emails=0, views_enabled=True)
    run()
    assert Notice.objects.get().facts["views"] == 7  # October's, the month the hours are for
