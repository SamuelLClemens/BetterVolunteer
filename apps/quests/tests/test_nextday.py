"""V2 "your next day" email: OFF by default (legal item 620); when on, one notice and email after a verified hour naming the member's next day, never for an unverified hour, never over the day's email ceiling or its own daily number, never to an opted-out member, a minor, staff or another market, and at most one within the gap."""

from datetime import timedelta

import pytest
from django.core import mail as outbox
from django.core.management import call_command

from apps.events.models import SignUp
from apps.notify import mail
from apps.notify.limits import Limits
from apps.notify.models import EmailDay, EmailOptOut, Notice
from apps.orgs.tests.conftest import make_user
from apps.quests import config, nextday
from apps.quests.nextdaykind import NEXT_DAY

from .conftest import NOW, TODAY, hour, make_day


@pytest.fixture
def on(set_quests):
    set_quests(next_day_enabled=True, next_day_per_day=20, next_day_keep_free_emails=0)
    return set_quests


@pytest.fixture
def run(django_capture_on_commit_callbacks):
    def send(now=NOW):
        with django_capture_on_commit_callbacks(execute=True):
            return nextday.send_due(now)

    return send


def ceiling(monkeypatch, number):
    limited = lambda: Limits(number, 100, 50)  # noqa: E731
    monkeypatch.setattr(mail, "limits", limited)
    monkeypatch.setattr(nextday, "limits", limited)


def member(model, name, org, status="verified", **fields):
    """A US member with one hour decided at NOW (verified unless `status` says otherwise)."""
    user = make_user(model, name)
    user.country = "US"
    for key, value in fields.items():
        setattr(user, key, value)
    user.save()
    hour(user, org, TODAY - timedelta(days=2), status=status)
    return user


def test_the_switch_is_off_in_the_data_file_and_nothing_is_sent(django_user_model, org, run):
    assert config.settings().next_day_enabled is False
    member(django_user_model, "vera", org)
    make_day(org)
    assert run() == 0
    assert not Notice.objects.exists() and not outbox.outbox


def test_a_due_member_gets_one_email_naming_the_day_they_joined(django_user_model, org, on, run):
    vera = member(django_user_model, "vera", org)
    joined = make_day(org, title="Shelf sorting", starts_at=NOW + timedelta(days=6))
    make_day(org, title="Pantry shift")  # sooner, but not joined
    SignUp.objects.create(event=joined, user=vera)
    assert run() == 1
    notice = Notice.objects.get(kind=NEXT_DAY)
    assert notice.facts["day"] == joined.pk and notice.facts["joined"] is True
    assert len(outbox.outbox) == 1 and "Shelf sorting" in outbox.outbox[0].subject


def test_without_a_joined_day_the_email_suggests_an_open_day(django_user_model, org, on, run):
    member(django_user_model, "vera", org)
    open_day = make_day(org)
    assert run() == 1
    facts = Notice.objects.get().facts
    assert facts["day"] == open_day.pk and facts["joined"] is False
    assert set(facts) == {"day", "title", "org", "on", "joined"}


def test_no_day_to_name_means_no_email(django_user_model, org, on, run):
    member(django_user_model, "vera", org)
    assert run() == 0
    assert not Notice.objects.exists()


@pytest.mark.parametrize("status", ["pending", "declined", "withdrawn", "corrected"])
def test_an_unverified_hour_never_sends_one(django_user_model, org, on, run, status):
    member(django_user_model, "vera", org, status=status)
    make_day(org)
    assert run() == 0


def test_an_hour_verified_long_ago_sends_nothing(django_user_model, org, on, run):
    vera = make_user(django_user_model, "vera")
    vera.country = "US"
    vera.save()
    hour(vera, org, TODAY - timedelta(days=40), decided=NOW - timedelta(days=30))
    make_day(org)
    assert run() == 0


def test_never_two_within_the_gap(django_user_model, org, on, run):
    vera = member(django_user_model, "vera", org)
    make_day(org, starts_at=NOW + timedelta(days=40))
    assert run() == 1
    assert run() == 0  # a second run the same day
    Notice.objects.update(
        created_at=NOW
    )  # the notice's own clock is the real one; the tests' clock is NOW
    later = NOW + timedelta(days=5)
    hour(vera, org, TODAY, decided=later)
    assert run(later) == 0  # inside the 14-day gap
    after = NOW + timedelta(days=15)
    hour(vera, org, TODAY, decided=after)
    assert run(after) == 1
    assert Notice.objects.filter(kind=NEXT_DAY).count() == 2


def test_an_opted_out_member_gets_no_notice_and_no_email(django_user_model, org, on, run):
    vera = member(django_user_model, "vera", org)
    EmailOptOut.objects.create(user=vera, kind=NEXT_DAY)
    make_day(org)
    assert run() == 0
    assert not Notice.objects.exists() and not outbox.outbox


def test_it_stays_inside_the_ceiling(django_user_model, org, on, run, monkeypatch):
    ceiling(monkeypatch, 3)
    for n in range(5):
        member(django_user_model, f"m{n}", org)
    make_day(org)
    assert run() == 3
    assert run() == 0
    assert len(outbox.outbox) == 3 == EmailDay.objects.get(day=mail.today()).sent


def test_the_last_emails_of_the_day_are_kept_free(django_user_model, org, on, run, monkeypatch):
    on(next_day_enabled=True, next_day_per_day=20, next_day_keep_free_emails=8)
    ceiling(monkeypatch, 10)
    for n in range(5):
        member(django_user_model, f"m{n}", org)
    make_day(org)
    assert run() == 2
    assert nextday.budget(NOW) == 0


def test_its_own_daily_number_holds_across_runs(django_user_model, org, on, run):
    on(next_day_enabled=True, next_day_per_day=2, next_day_keep_free_emails=0)
    for n in range(5):
        member(django_user_model, f"m{n}", org)
    make_day(org)
    assert run() == 2
    assert run() == 0


def test_staff_inactive_minors_and_other_markets_are_never_written_to(
    django_user_model, org, on, run, monkeypatch
):
    ok = member(django_user_model, "ok", org)
    member(django_user_model, "staff", org, is_staff=True)
    member(django_user_model, "closed", org, is_active=False)
    member(django_user_model, "noemail", org, email="")
    member(django_user_model, "host", org, start="nonprofit")
    young = member(django_user_model, "young", org)
    member(django_user_model, "abroad", org, country="IL")
    monkeypatch.setattr(nextday.markets, "others", lambda: ("IL",))
    monkeypatch.setattr(nextday.minors, "is_minor", lambda user: user.pk == young.pk)
    make_day(org)
    assert run() == 1
    assert list(Notice.objects.values_list("user_id", flat=True)) == [ok.pk]


def test_the_daily_job_runs_it_only_while_the_switch_is_on(
    django_user_model, org, set_quests, capsys
):
    member(django_user_model, "vera", org)
    make_day(org)
    call_command("notify_openings")
    assert "next-day emails" not in capsys.readouterr().out
    set_quests(next_day_enabled=True)
    call_command("notify_openings")
    assert "next-day emails" in capsys.readouterr().out
