"""A crew signs up for a day together (slice SO1): the proof that a crew of three signs up together with held places, that nobody is signed up without their own tap, and every refusal."""

from datetime import timedelta

import pytest

from apps.crews import config, holds, rules, signup
from apps.crews.models import CrewDay, Hold
from apps.events import services as events
from apps.events.models import Event, Role, SignUp
from apps.notify.kinds import CREW_DAY_HELD
from apps.notify.models import Notice
from apps.orgs.services import RuleError

from .conftest import make_day

pytestmark = pytest.mark.django_db


def fresh(day):
    """The day as the next request reads it (no counts carried over)."""
    return Event.objects.get(pk=day.pk)


def test_a_crew_of_three_signs_up_together_with_held_places(
    crew, day, volunteer, second_volunteer, third
):
    made = signup.sign_up(volunteer, crew, day)
    assert (made.crew, made.event) == (crew, day)
    assert list(SignUp.objects.filter(event=day).values_list("user", flat=True)) == [volunteer.pk]
    rows = {hold.user_id: hold for hold in Hold.objects.filter(crew_day=made)}
    assert set(rows) == {volunteer.pk, second_volunteer.pk, third.pk}
    assert rows[volunteer.pk].state == "joined"
    assert rows[second_volunteer.pk].state == rows[third.pk].state == "held"
    now = fresh(day)
    assert (now.taken_count, now.held_count, now.spots_left) == (1, 2, 2)
    told = Notice.objects.filter(kind=CREW_DAY_HELD)
    assert {notice.user_id for notice in told} == {second_volunteer.pk, third.pk}


def test_nobody_is_signed_up_without_their_own_tap(crew, day, volunteer, second_volunteer, third):
    signup.sign_up(volunteer, crew, day)
    assert not events.signed_up(second_volunteer, day)
    assert not events.signed_up(third, day)


def test_held_places_keep_everyone_else_out(crew, org, clock, volunteer, outsider):
    day = make_day(org, capacity=3)
    signup.sign_up(volunteer, crew, day)  # one signed up, two held: the day is full
    assert fresh(day).is_full
    with pytest.raises(RuleError, match="full"):
        events.join(outsider, day)
    assert not events.signed_up(outsider, day)


def test_a_member_takes_the_held_place_with_one_tap(crew, day, volunteer, second_volunteer):
    signup.sign_up(volunteer, crew, day)
    holds.confirm(second_volunteer, day)
    assert events.signed_up(second_volunteer, day)
    now = fresh(day)
    assert (now.taken_count, now.held_count) == (2, 1)  # the place counts once


def test_a_plain_join_also_takes_the_held_place(crew, day, volunteer, third):
    signup.sign_up(volunteer, crew, day)
    events.join(third, day)
    assert events.signed_up(third, day)
    assert Hold.objects.get(user=third).state == "joined"
    now = fresh(day)
    assert (now.taken_count, now.held_count) == (2, 1)


def test_a_member_may_hand_the_place_back(crew, day, volunteer, second_volunteer):
    signup.sign_up(volunteer, crew, day)
    holds.release(second_volunteer, day)
    assert Hold.objects.get(user=second_volunteer).state == "cancelled"
    assert fresh(day).held_count == 1
    assert not events.signed_up(second_volunteer, day)


def test_leaving_the_crew_gives_the_held_place_back(crew, day, volunteer, second_volunteer):
    signup.sign_up(volunteer, crew, day)
    rules.leave(second_volunteer, crew)
    assert Hold.objects.get(user=second_volunteer).state == "cancelled"
    assert fresh(day).held_count == 1


def test_all_or_nothing_when_the_day_cannot_take_the_whole_crew(crew, org, clock, volunteer):
    day = make_day(org, capacity=2)
    with pytest.raises(RuleError, match="needs 3 places and only 2 are free"):
        signup.sign_up(volunteer, crew, day)
    assert not SignUp.objects.filter(event=day).exists()
    assert not Hold.objects.exists() and not CrewDay.objects.exists()
    assert not Notice.objects.filter(kind=CREW_DAY_HELD).exists()


def test_a_member_already_signed_up_is_not_held(crew, day, volunteer, second_volunteer, third):
    events.join(second_volunteer, day)
    made = signup.sign_up(volunteer, crew, day)
    states = {hold.user_id: hold.state for hold in Hold.objects.filter(crew_day=made)}
    assert states == {volunteer.pk: "joined", second_volunteer.pk: "joined", third.pk: "held"}
    assert fresh(day).spots_left == 5 - 2 - 1  # Vera and Walt signed up, Xena held


def test_a_day_without_a_limit_still_asks_each_member(
    crew, org, clock, volunteer, second_volunteer
):
    day = make_day(org, capacity=None)
    signup.sign_up(volunteer, crew, day)
    assert fresh(day).spots_left is None
    assert not events.signed_up(second_volunteer, day)
    holds.confirm(second_volunteer, day)
    assert events.signed_up(second_volunteer, day)


def test_only_a_member_may_sign_the_crew_up(crew, day, outsider):
    with pytest.raises(RuleError, match="not in this crew"):
        signup.sign_up(outsider, crew, day)


def test_a_crew_of_one_cannot_sign_up(crews_on, day, volunteer):
    alone = rules.create(volunteer, "Just me")
    with pytest.raises(RuleError, match="from 2 members"):
        signup.sign_up(volunteer, alone, day)


def test_the_same_crew_cannot_sign_up_for_the_day_twice(crew, day, volunteer, second_volunteer):
    signup.sign_up(volunteer, crew, day)
    with pytest.raises(RuleError, match="already signed up"):
        signup.sign_up(second_volunteer, crew, day)


def test_a_day_with_roles_is_refused(crew, day, volunteer):
    Role.objects.create(event=day, name="Sorter", spots=3)
    with pytest.raises(RuleError, match="choose a role"):
        signup.sign_up(volunteer, crew, day)
    assert not Hold.objects.exists()


def test_a_cancelled_or_finished_day_is_refused(crew, org, clock, volunteer):
    cancelled = make_day(org, capacity=5, status="cancelled")
    finished = make_day(
        org,
        capacity=5,
        starts_at=clock.now - timedelta(days=2),
        ends_at=clock.now - timedelta(days=1),
    )
    for closed in (cancelled, finished):
        with pytest.raises(RuleError, match="no longer open"):
            signup.sign_up(volunteer, crew, closed)


def test_nothing_happens_while_the_switch_is_off(crew, day, volunteer, monkeypatch):
    monkeypatch.setattr(config, "crews_enabled", lambda: False)
    with pytest.raises(RuleError, match="switched off"):
        signup.sign_up(volunteer, crew, day)
    assert not Hold.objects.exists()
