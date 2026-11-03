"""H4 tests, hours a clean check-in vouches for: a missed check-out is offered the last reading inside as its end and verifies by rule within the margin, a hand-logged entry inside a clean check-in verifies by a named rule, hours a check-in already made are never logged twice, and everything else waits for the team."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.checkin import recover, watch
from apps.checkin.models import CheckIn
from apps.events.models import SignUp
from apps.hours.models import HourAudit, HourEntry

from .conftest import OUTSIDE, arrive
from .h4 import NOW, at, evening, log, missed, newest  # noqa: F401  (`evening` sets the clock for every test here)
from .test_pages import day_url

# --- A missed check-out ------------------------------------------------------------------------


def test_a_missed_check_out_is_offered_the_last_reading_inside(client, volunteer, held):
    missed(volunteer, held)
    client.force_login(volunteer)
    page = client.get(reverse("hours:new"), {"day": held.pk})
    offer = page.context["recovery"]
    assert (offer.start, offer.end, offer.reading) == ("09:15", "11:30", at(held, 143))
    assert page.context["form"].initial["start"] == "09:15"
    assert "last position reading inside the venue was at" in page.content.decode()
    panel = client.get(day_url(held)).content.decode()
    assert "Log my hours until then" in panel and "11:23" in panel


def test_ending_at_the_reading_verifies_by_a_named_rule_and_closes_the_check_in(
    client, volunteer, held
):
    missed(volunteer, held)
    client.force_login(volunteer)
    response = log(client, held, "09:15", "11:30")
    assert response.status_code == 302
    entry = newest(volunteer)
    assert (entry.status, entry.auto_rule, entry.decided_by) == (
        "verified",
        "recovered_checkout",
        None,
    )
    assert (
        entry.minutes == 135
        and HourAudit.objects.filter(entry=entry, action="verified", actor=None).exists()
    )
    mine = volunteer.checkins.get()
    assert (mine.outcome, mine.entry, mine.out_method) == ("verified", entry, "recovered")
    assert mine.checked_out_at == entry.ends_at
    assert "Check-out missed" in client.get(reverse("hours:mine")).content.decode()
    assert "Log my hours until then" not in client.get(day_url(held)).content.decode()


def test_within_ten_minutes_after_the_reading_still_verifies_beyond_it_the_team_decides(
    client, volunteer, held
):
    missed(volunteer, held)  # last reading 11:23: the margin runs to 11:33
    client.force_login(volunteer)
    log(client, held, "09:15", "11:30")
    assert newest(volunteer).status == "verified"
    HourEntry.objects.all().delete()
    CheckIn.objects.update(outcome="open", checked_out_at=None, entry=None, out_method="")
    log(client, held, "09:15", "11:45")
    entry = newest(volunteer)
    assert (entry.status, entry.auto_rule) == ("pending", "")
    mine = volunteer.checkins.get()
    assert (mine.outcome, mine.entry) == ("review", entry)  # the team sees the check-in beside it


def test_the_team_sees_the_readings_beside_a_recovered_entry(
    client, volunteer, held, coordinator, org
):
    missed(volunteer, held)
    client.force_login(volunteer)
    log(client, held, "09:15", "11:45")
    client.force_login(coordinator)
    entry = newest(volunteer)
    html = client.get(
        reverse("hours:review", kwargs={"org": org.slug, "pk": entry.pk})
    ).content.decode()
    assert "Position readings" in html and "2 inside, 0 outside, 0 unusable" in html
    assert "never checked out; the person ended these hours there" in html


def test_starting_before_the_check_in_goes_to_the_team(client, volunteer, held):
    missed(volunteer, held)  # arrived 09:07
    client.force_login(volunteer)
    log(client, held, "09:00", "11:30")
    assert newest(volunteer).status == "pending"


def test_the_hours_stay_inside_the_days_window(client, volunteer, held):
    missed(volunteer, held, last=179)  # read inside at 11:59
    client.force_login(volunteer)
    page = client.get(reverse("hours:new"), {"day": held.pk})
    assert page.context["recovery"].end == "12:00"
    log(client, held, "09:15", "12:00")
    assert newest(volunteer).status == "verified"


@pytest.mark.parametrize("reading", [OUTSIDE, None])
def test_a_stay_that_was_not_clean_is_not_offered_and_waits(client, volunteer, held, reading):
    arrive(volunteer, held, reading, minutes=7)  # outside, or no position at all
    client.force_login(volunteer)
    assert client.get(reverse("hours:new"), {"day": held.pk}).context["recovery"] is None
    log(client, held, "09:15", "11:30")
    assert newest(volunteer).status == "pending"


def test_a_reading_outside_during_the_stay_means_the_team_decides(client, volunteer, held):
    missed(volunteer, held)
    watch.record(volunteer, held, OUTSIDE, now=at(held, 100))
    client.force_login(volunteer)
    assert client.get(reverse("hours:new"), {"day": held.pk}).context["recovery"] is None
    log(client, held, "09:15", "11:30")
    assert newest(volunteer).status == "pending"


def test_a_check_in_with_no_reading_after_it_vouches_for_too_little(client, volunteer, held):
    missed(
        volunteer, held, last=0
    )  # the page was closed straight away: only the check-in's own reading
    client.force_login(volunteer)
    assert client.get(reverse("hours:new"), {"day": held.pk}).context["recovery"] is None


def test_before_the_time_to_check_out_is_over_nothing_is_offered(
    client, volunteer, held, monkeypatch
):
    missed(volunteer, held)
    monkeypatch.setattr(timezone, "now", lambda: held.ends_at + timedelta(hours=1))
    client.force_login(volunteer)
    assert client.get(reverse("hours:new"), {"day": held.pk}).context["recovery"] is None
    log(client, held, "09:15", "11:30")
    assert newest(volunteer).status == "pending"  # the person can still check out


def test_nobody_else_is_offered_or_verified_by_my_check_in(
    client, volunteer, second_volunteer, held
):
    missed(volunteer, held)
    SignUp.objects.create(event=held, user=second_volunteer)
    client.force_login(second_volunteer)
    assert client.get(reverse("hours:new"), {"day": held.pk}).context["recovery"] is None
    log(client, held, "09:15", "11:30")
    assert newest(second_volunteer).status == "pending"
    assert volunteer.checkins.get().outcome == "open"  # and mine was not closed by their entry


def test_nothing_is_offered_once_hours_were_logged_for_that_time_another_way(
    client, volunteer, org, held
):
    missed(volunteer, held)
    client.force_login(volunteer)
    log(
        client, held, "09:15", "11:30", org=org
    )  # by the nonprofit's page, not the day's: verified by rule
    assert newest(volunteer).auto_rule == "recovered_checkout"
    assert recover.offer(volunteer, held, NOW) is None
    assert volunteer.checkins.get().outcome == "verified"  # the missed check-out is closed by it
    assert "Log my hours until then" not in client.get(day_url(held)).content.decode()
