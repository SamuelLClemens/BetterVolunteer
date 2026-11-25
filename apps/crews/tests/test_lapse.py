"""A held place lapses after 24 hours (slice SO1): the exact boundary on a pinned clock, a hold never outliving the day's start, the places going back to everyone and to the waiting list, and the daily command."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command

from apps.crews import config, holds, signup
from apps.crews.models import Hold
from apps.events import services as events
from apps.events.models import Event
from apps.notify.kinds import HOLD_LAPSED
from apps.notify.models import Notice
from apps.orgs.services import RuleError
from apps.volunteers import waiting
from apps.volunteers.kinds import SPOT_OPENED

from .conftest import make_day

pytestmark = pytest.mark.django_db


def fresh(day):
    return Event.objects.get(pk=day.pk)


def test_the_hold_lapses_after_24_hours(crew, day, clock, volunteer, second_volunteer, third):
    made = signup.sign_up(volunteer, crew, day)
    held = Hold.objects.filter(crew_day=made, state="held")
    assert {hold.expires_at for hold in held} == {clock.now + timedelta(hours=24)}
    clock.advance(hours=23, minutes=59, seconds=59)  # one second before the hold ends
    assert fresh(day).spots_left == 2 and holds.lapse_due() == 0
    clock.advance(seconds=1)  # 24 hours after the sign-up
    now = fresh(day)
    assert (now.held_count, now.spots_left) == (0, 4)  # the places are free again at once
    assert holds.lapse_due() == 2  # and the job marks and tells them
    assert set(Hold.objects.filter(crew_day=made).values_list("state", flat=True)) == {
        "joined",
        "lapsed",
    }
    told = Notice.objects.filter(kind=HOLD_LAPSED)
    assert {notice.user_id for notice in told} == {second_volunteer.pk, third.pk}
    assert holds.lapse_due() == 0  # a second run changes and tells nothing
    assert Notice.objects.filter(kind=HOLD_LAPSED).count() == 2


def test_a_lapsed_place_cannot_be_taken_with_the_old_hold(crew, day, clock, volunteer, third):
    signup.sign_up(volunteer, crew, day)
    clock.advance(hours=24)
    with pytest.raises(RuleError, match="run out"):
        holds.confirm(third, day)
    events.join(third, day)  # joining is still allowed: it is an ordinary place now
    assert events.signed_up(third, day)


def test_a_stranger_can_take_a_lapsed_place_without_any_job(crew, org, clock, volunteer, outsider):
    day = make_day(org, capacity=3)
    signup.sign_up(volunteer, crew, day)
    clock.advance(hours=24)
    events.join(outsider, day)
    assert events.signed_up(outsider, day)
    assert Hold.objects.filter(state="lapsed").count() == 2  # the join settled them first


def test_a_hold_never_outlives_the_start_of_the_day(crew, org, clock, volunteer):
    soon = make_day(org, capacity=5, starts_at=clock.now + timedelta(hours=6))
    made = signup.sign_up(volunteer, crew, soon)
    expires = set(
        Hold.objects.filter(crew_day=made, state="held").values_list("expires_at", flat=True)
    )
    assert expires == {soon.starts_at}


def test_a_day_already_under_way_holds_until_it_ends(crew, org, clock, volunteer):
    under_way = make_day(
        org,
        capacity=5,
        starts_at=clock.now - timedelta(hours=1),
        ends_at=clock.now + timedelta(hours=3),
    )
    made = signup.sign_up(volunteer, crew, under_way)
    expires = set(
        Hold.objects.filter(crew_day=made, state="held").values_list("expires_at", flat=True)
    )
    assert expires == {under_way.ends_at}


def test_the_hold_hours_come_from_the_data_file(crew, day, clock, volunteer, monkeypatch):
    monkeypatch.setattr(config, "hold_hours", lambda: 2)
    made = signup.sign_up(volunteer, crew, day)
    expires = set(
        Hold.objects.filter(crew_day=made, state="held").values_list("expires_at", flat=True)
    )
    assert expires == {clock.now + timedelta(hours=2)}


def test_a_lapse_offers_the_places_to_the_waiting_list(crew, org, clock, volunteer, outsider):
    day = make_day(org, capacity=3)
    signup.sign_up(volunteer, crew, day)  # one signed up, two held: full
    assert waiting.wait(outsider, day) == "waiting"
    clock.advance(hours=24)
    assert holds.lapse_due() == 2
    assert events.signed_up(outsider, day)  # the first in line moved in
    assert Notice.objects.filter(user=outsider, kind=SPOT_OPENED).count() == 1
    assert not day.waiters.exists()


def test_a_released_place_goes_to_the_waiting_list(
    crew, org, clock, volunteer, second_volunteer, outsider
):
    day = make_day(org, capacity=3)
    signup.sign_up(volunteer, crew, day)
    waiting.wait(outsider, day)
    holds.release(second_volunteer, day)
    assert events.signed_up(outsider, day)


def test_the_daily_command_lapses_and_says_how_many(crew, day, clock, volunteer):
    signup.sign_up(volunteer, crew, day)
    clock.advance(hours=24)
    out = StringIO()
    call_command("lapse_holds", stdout=out)
    assert out.getvalue().strip() == "2 held places lapsed"
    out = StringIO()
    call_command("lapse_holds", stdout=out)
    assert out.getvalue().strip() == "0 held places lapsed"


def test_the_openings_job_carries_the_lapse_only_while_a_switch_is_on(crews_on, day, clock):
    out = StringIO()
    call_command("notify_openings", stdout=out)
    assert "0 held places lapsed" in out.getvalue()


def test_nothing_lapses_or_is_asked_while_both_switches_are_off(day, django_assert_num_queries):
    out = StringIO()
    call_command("notify_openings", stdout=out)
    assert "held places" not in out.getvalue()
    with django_assert_num_queries(0):
        assert holds.lapse_due() == 0
        assert holds.live_count(day) == 0
        assert holds.settle(day) == 0
