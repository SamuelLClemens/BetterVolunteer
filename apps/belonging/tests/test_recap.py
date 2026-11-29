"""Recaps (SO2): a recap is made when a check-out is saved, so it appears at check-out and always inside two hours; only a check-out whose hours were recorded or wait for the team makes one; a check-out saved long after it happened makes none; nobody gets two; a minor gets none; and with recaps off a check-in or check-out costs no query here."""

from datetime import timedelta

import pytest

from apps.belonging import recaps, signals
from apps.belonging.models import Recap
from apps.checkin import services
from apps.checkin.models import CheckIn
from apps.events.models import SignUp
from apps.notify import kinds
from apps.notify.models import Notice

from .conftest import INSIDE, NOW, OUTSIDE, arrive, finish, leave, make_day, minor

pytestmark = pytest.mark.django_db


def test_a_recap_appears_within_two_hours_of_check_out(recaps_on, clock, day, volunteer):
    arrive(volunteer, day)
    out = leave(volunteer, day)
    recap = Recap.objects.get(user=volunteer, event=day)
    assert out.checked_out_at == NOW
    assert recap.created_at - out.checked_out_at <= timedelta(hours=2)
    clock.advance(minutes=119)
    assert recaps.find_for(volunteer, day.pk) == recap
    note = Notice.objects.get(user=volunteer, kind="recap_ready")
    assert note.facts["event"] == day.pk and note.key == f"recap-{day.pk}"


def test_the_notice_leads_to_the_recap_and_names_only_the_day(recaps_on, clock, day, volunteer):
    finish(volunteer, day)
    note = Notice.objects.get(user=volunteer, kind="recap_ready")
    written = kinds.get("recap_ready").write(note.facts)
    assert written.title == "Your recap is ready"
    assert "Pantry shift" in written.body
    assert written.link == ("belonging:recap", {"event": day.pk})
    assert kinds.get("recap_ready").email is False


def test_a_check_out_that_waits_for_review_makes_a_recap_too(recaps_on, clock, day, volunteer):
    arrive(volunteer, day)
    out = leave(volunteer, day, reading=OUTSIDE)
    assert out.outcome == "review"
    assert Recap.objects.filter(user=volunteer, event=day).count() == 1


def test_a_check_out_with_no_hours_makes_no_recap(recaps_on, clock, day, volunteer):
    arrive(volunteer, day, minutes=118)  # two minutes inside the day: under the shortest entry
    out = leave(volunteer, day)
    assert out.outcome == "no_hours"
    assert not Recap.objects.exists() and not Notice.objects.filter(kind="recap_ready").exists()


def test_a_check_out_saved_three_hours_after_it_happened_makes_none(
    recaps_on, clock, org, volunteer
):
    start = clock.now - timedelta(hours=6)
    long_day = make_day(org, starts_at=start, ends_at=clock.now + timedelta(hours=2))
    SignUp.objects.create(event=long_day, user=volunteer)
    services.check_in(volunteer, long_day, INSIDE, now=start + timedelta(minutes=5))
    done = services.check_out(
        volunteer, long_day, INSIDE, now=clock.now, at=start + timedelta(hours=3)
    )
    assert clock.now - done.checked_out_at == timedelta(hours=3)
    assert not Recap.objects.exists()


def test_a_check_out_saved_ninety_minutes_late_still_makes_one(recaps_on, clock, org, volunteer):
    start = clock.now - timedelta(hours=6)
    long_day = make_day(org, starts_at=start, ends_at=clock.now + timedelta(hours=2))
    SignUp.objects.create(event=long_day, user=volunteer)
    services.check_in(volunteer, long_day, INSIDE, now=start + timedelta(minutes=5))
    services.check_out(
        volunteer, long_day, INSIDE, now=clock.now, at=clock.now - timedelta(minutes=90)
    )
    assert Recap.objects.filter(user=volunteer, event=long_day).exists()


def test_saving_the_check_in_again_makes_no_second_recap_or_notice(
    recaps_on, clock, day, volunteer
):
    done = finish(volunteer, day)
    CheckIn.objects.get(pk=done.pk).save()
    recaps.make(done)
    assert Recap.objects.filter(user=volunteer).count() == 1
    assert Notice.objects.filter(user=volunteer, kind="recap_ready").count() == 1


def test_recaps_off_makes_nothing(clock, day, volunteer):
    finish(volunteer, day)
    assert not Recap.objects.exists() and not Notice.objects.filter(kind="recap_ready").exists()


def test_with_recaps_off_the_receiver_costs_no_query(db, django_assert_num_queries):
    instance = CheckIn(outcome="verified", checked_out_at=NOW)  # in memory only
    with django_assert_num_queries(0):
        signals.made_a_recap_at_check_out(CheckIn, instance)


def test_a_check_in_costs_no_query_here_even_with_recaps_on(recaps_on, django_assert_num_queries):
    with django_assert_num_queries(0):
        signals.made_a_recap_at_check_out(CheckIn, CheckIn(outcome="open", checked_out_at=None))


def test_a_minor_gets_no_recap(recaps_on, clock, day, volunteer, monkeypatch):
    minor(monkeypatch, volunteer)
    finish(volunteer, day)
    assert not Recap.objects.exists()


def test_a_minor_gets_one_when_the_minors_switch_is_on(
    recaps_on, clock, day, volunteer, monkeypatch
):
    from apps.belonging import config  # noqa: PLC0415

    minor(monkeypatch, volunteer)
    monkeypatch.setattr(config, "minors_enabled", lambda: True)
    finish(volunteer, day)
    assert Recap.objects.filter(user=volunteer).count() == 1


def test_only_the_owner_finds_a_recap(recaps_on, clock, day, volunteer, second_volunteer):
    finish(volunteer, day)
    assert recaps.find_for(volunteer, day.pk) is not None
    assert recaps.find_for(second_volunteer, day.pk) is None


def test_the_window_is_a_number_in_the_data_file():
    from apps.belonging import config  # noqa: PLC0415

    assert config.recap_window() == 120
