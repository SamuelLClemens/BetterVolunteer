"""Bring a buddy (slice SO1): a signed-up member holds one place for a friend, shares the link over WhatsApp, text or email, the friend takes it, and the place lapses after 24 hours like any hold."""

from datetime import timedelta
from urllib.parse import unquote

import pytest
from django.db import IntegrityError, transaction

from apps.crews import buddy, config, holds
from apps.crews.models import Hold
from apps.events import services as events
from apps.events.models import Event, Role
from apps.notify.kinds import BUDDY_JOINED, HOLD_LAPSED
from apps.notify.models import Notice
from apps.orgs.services import RuleError

from .conftest import make_day

pytestmark = pytest.mark.django_db


def fresh(day):
    return Event.objects.get(pk=day.pk)


@pytest.fixture
def signed(both_on, day, volunteer):
    """Vera is signed up for the day."""
    events.join(volunteer, day)
    return day


def test_a_signed_up_member_holds_one_place_for_a_friend(signed, clock, volunteer):
    hold = buddy.share(volunteer, signed)
    assert (hold.kind, hold.sharer, hold.state) == ("buddy", volunteer, "held")
    assert len(hold.token) >= 30 and hold.expires_at == clock.now + timedelta(hours=24)
    now = fresh(signed)
    assert (now.taken_count, now.held_count, now.spots_left) == (1, 1, 3)


def test_a_second_tap_returns_the_same_hold(signed, volunteer):
    assert buddy.share(volunteer, signed) == buddy.share(volunteer, signed)
    assert Hold.objects.filter(kind="buddy").count() == 1


def test_only_a_member_who_is_signed_up_may_bring_a_buddy(both_on, day, volunteer):
    with pytest.raises(RuleError, match="Sign up for this day first"):
        buddy.share(volunteer, day)


def test_a_member_holds_only_so_many_places_for_friends_at_once(
    signed, org, volunteer, monkeypatch
):
    monkeypatch.setattr(config, "max_open_shares", lambda: 1)
    buddy.share(volunteer, signed)
    other = make_day(org, capacity=5, title="Second")
    events.join(volunteer, other)
    with pytest.raises(RuleError, match="1 places for friends"):
        buddy.share(volunteer, other)


def test_no_place_free_means_no_hold(both_on, org, clock, volunteer):
    day = make_day(org, capacity=1)
    events.join(volunteer, day)
    with pytest.raises(RuleError, match="No place is free"):
        buddy.share(volunteer, day)


def test_a_day_with_roles_is_refused(signed, volunteer):
    Role.objects.create(event=signed, name="Sorter", spots=3)
    with pytest.raises(RuleError, match="choose a role"):
        buddy.share(volunteer, signed)


def test_the_friend_takes_the_place_and_the_sharer_is_told(signed, volunteer, second_volunteer):
    hold = buddy.share(volunteer, signed)
    buddy.claim(second_volunteer, hold.token)
    hold.refresh_from_db()
    assert (hold.state, hold.user) == ("joined", second_volunteer)
    assert events.signed_up(second_volunteer, signed)
    now = fresh(signed)
    assert (now.taken_count, now.held_count) == (2, 0)
    told = Notice.objects.get(kind=BUDDY_JOINED)
    assert told.user == volunteer and told.facts["name"] == "Walt"


def test_the_sharer_cannot_take_their_own_place(signed, volunteer):
    hold = buddy.share(volunteer, signed)
    with pytest.raises(RuleError, match="your own link"):
        buddy.claim(volunteer, hold.token)


def test_a_place_is_taken_only_once(signed, volunteer, second_volunteer, third):
    hold = buddy.share(volunteer, signed)
    buddy.claim(second_volunteer, hold.token)
    with pytest.raises(RuleError, match="already been taken"):
        buddy.claim(third, hold.token)
    assert not events.signed_up(third, signed)


def test_someone_already_signed_up_cannot_take_it_too(signed, volunteer, second_volunteer):
    hold = buddy.share(volunteer, signed)
    events.join(second_volunteer, signed)
    with pytest.raises(RuleError, match="already signed up"):
        buddy.claim(second_volunteer, hold.token)


def test_the_place_lapses_after_24_hours(signed, clock, volunteer, second_volunteer):
    hold = buddy.share(volunteer, signed)
    clock.advance(hours=23, minutes=59, seconds=59)
    assert fresh(signed).held_count == 1
    clock.advance(seconds=1)
    now = fresh(signed)
    assert (now.held_count, now.spots_left) == (0, 4)
    with pytest.raises(RuleError, match="not taken in time"):
        buddy.claim(second_volunteer, hold.token)
    assert (
        holds.lapse_due() == 1
    )  # the job marks it and tells the sharer (a refused claim rolls its own writes back)
    hold.refresh_from_db()
    assert hold.state == "lapsed"
    told = Notice.objects.get(kind=HOLD_LAPSED)
    assert told.user == volunteer and told.facts["source"] == "buddy"
    assert holds.lapse_due() == 0


def test_a_hold_for_a_friend_never_outlives_the_start_of_the_day(both_on, org, clock, volunteer):
    soon = make_day(org, capacity=5, starts_at=clock.now + timedelta(hours=6))
    events.join(volunteer, soon)
    assert buddy.share(volunteer, soon).expires_at == soon.starts_at


def test_the_sharer_may_give_the_place_back_before_the_friend_takes_it(signed, volunteer):
    hold = buddy.share(volunteer, signed)
    buddy.cancel(volunteer, hold.pk)
    hold.refresh_from_db()
    assert hold.state == "cancelled" and fresh(signed).held_count == 0
    with pytest.raises(RuleError, match="no longer held"):
        buddy.cancel(volunteer, hold.pk)


def test_a_link_that_never_existed_does_not_work(signed, second_volunteer):
    assert buddy.find("nonsense") is None
    with pytest.raises(RuleError, match="does not work"):
        buddy.claim(second_volunteer, "nonsense")


def test_the_three_ways_to_share_carry_only_the_sentence_and_the_link():
    links = buddy.share_links("https://example.org/en/buddy/abc/", "Pantry shift", "Vera")
    sentence = (
        "Vera saved you a place on Pantry shift. Take it here: https://example.org/en/buddy/abc/"
    )
    assert links["whatsapp"].startswith("https://wa.me/?text=")
    assert unquote(links["whatsapp"].split("text=")[1]) == sentence
    assert (
        links["sms"].startswith("sms:?&body=")
        and unquote(links["sms"].split("body=")[1]) == sentence
    )
    assert links["email"].startswith("mailto:?subject=")
    assert (
        "@" not in links["email"].split("subject=")[0]
    )  # no address: the person's own app asks for it


def test_nothing_is_held_while_the_switch_is_off(day, volunteer):
    events.join(volunteer, day)
    with pytest.raises(RuleError, match="switched off"):
        buddy.share(volunteer, day)


def test_the_database_allows_one_live_share_a_day_and_one_live_hold_a_person(
    signed, volunteer, second_volunteer, clock
):
    expires = clock.now + timedelta(hours=1)
    Hold.objects.create(kind="buddy", event=signed, sharer=volunteer, token="a", expires_at=expires)
    with pytest.raises(IntegrityError), transaction.atomic():
        Hold.objects.create(
            kind="buddy", event=signed, sharer=volunteer, token="b", expires_at=expires
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        Hold.objects.create(
            kind="buddy", event=signed, sharer=second_volunteer, token="a", expires_at=expires
        )
