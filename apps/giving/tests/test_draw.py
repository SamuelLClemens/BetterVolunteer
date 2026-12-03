"""Prize draws (BZ9), the rules: approval opens one draw and makes no offer, one equal entry per member, the frozen list and published method repeat the pick, a decline or a missed answer passes the prize on, acceptance makes one voucher with a clean ledger, the prize is on no list, and entry lists are deleted while the count and fingerprint stay."""

import hashlib
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.benefits import ledger
from apps.benefits.models import Offer, Reservation
from apps.giving import draw, grant
from apps.giving.draw_models import Draw, DrawEntry, DrawResult
from apps.levels.tests.conftest import give_hours
from apps.quests import minors

pytestmark = pytest.mark.django_db


@pytest.fixture
def winners_on(giving_on, engine_on):
    giving_on(grants_enabled=True, winners_enabled=True)


@pytest.fixture
def prize(make_pledge, staff_member, winners_on):
    """An approved draw pledge of Corner Shop: one free shirt, entries open for ten days."""
    last = timezone.localdate() + timedelta(days=10)
    return make_pledge("approved", staff=staff_member, units=1, draw=True, ends_on=last)


def after_close(found, days=0):
    return found.closes_at + timedelta(minutes=1, days=days)


def test_approval_opens_one_draw_and_makes_no_offer(prize):
    found = prize.prize_draw
    assert found.state == "open" and found.method == draw.METHOD
    assert found.seed_commit == hashlib.sha256(found.seed.encode()).hexdigest()
    assert prize.offer_id is None and Offer.objects.count() == 0
    assert draw.open_for(prize) == found and Draw.objects.count() == 1


def test_no_draw_while_the_switch_is_off(giving_on, engine_on, make_pledge, staff_member):
    giving_on(grants_enabled=True)
    last = timezone.localdate() + timedelta(days=10)
    with pytest.raises(ValidationError):
        make_pledge("approved", staff=staff_member, units=1, draw=True, ends_on=last)
    assert Draw.objects.count() == 0


@pytest.mark.parametrize(
    "fields",
    [{"units": 2}, {"ends_on": None}, {"ends_on": "short"}],
)
def test_a_draw_pledge_needs_one_prize_and_a_window(winners_on, make_pledge, fields):
    values = {"units": 1, "draw": True, "ends_on": timezone.localdate() + timedelta(days=10)}
    values.update(fields)
    if values["ends_on"] == "short":
        values["ends_on"] = timezone.localdate() + timedelta(days=2)
    with pytest.raises(ValidationError):
        make_pledge(**values)


def test_a_drawn_gift_card_above_the_yearly_cap_is_refused(giving_on, engine_on, make_pledge):
    giving_on(grants_enabled=True, gift_amounts_enabled=True, winners_enabled=True)
    last = timezone.localdate() + timedelta(days=10)
    card = {"kind": "gift_card", "units": None, "draw": True, "ends_on": last}
    with pytest.raises(ValidationError) as error:
        make_pledge(**card, face_value_minor=50_000, total_minor=50_000)  # 500 over a cap of 100
    assert "draw" in error.value.message_dict
    assert make_pledge(**card, face_value_minor=5_000, total_minor=5_000).draw


def test_one_equal_entry_each(prize, members):
    (member,) = members(1)
    found = prize.prize_draw
    assert draw.enter(member, found) == (True, "")
    assert draw.enter(member, found) == (True, "")
    assert DrawEntry.objects.filter(draw=found, member=member).count() == 1
    assert draw.leave(member, found) and not DrawEntry.objects.exists()


def test_hours_add_no_weight(prize, members):
    """A member with 8 hours and one with 400 hours each hold one row, and the method reads only the list."""
    few, many = members(1, hours=8)[0], members(1, hours=400)[0]
    found = prize.prize_draw
    draw.enter(few, found)
    draw.enter(many, found)
    assert list(found.entries.values_list("member_id", flat=True)) == [few.pk, many.pk]
    assert {f.name for f in DrawEntry._meta.fields} == {"id", "draw", "member", "entered_at"}


def test_staff_own_team_and_minors_are_refused(
    prize, members, staff_member, shop_owner, org, monkeypatch
):
    found, now = prize.prize_draw, timezone.now()
    assert draw.entry_refusal(staff_member, found, now) == "staff"
    give_hours(shop_owner, org, 8)
    assert draw.entry_refusal(shop_owner, found, now) == "own_business"
    (young,) = members(1)
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == young.pk)
    assert draw.entry_refusal(young, found, now) == "minor"


def test_no_entries_after_the_close(prize, members):
    (member,) = members(1)
    found = prize.prize_draw
    assert draw.enter(member, found, after_close(found)) == (False, "closed")


def test_nobody_entered_leaves_the_draw_unclaimed(prize):
    found = prize.prize_draw
    assert draw.run(found, found.closes_at - timedelta(minutes=1)) is None
    assert draw.run(found, after_close(found)) is None
    found.refresh_from_db()
    assert found.state == "unclaimed" and found.entries_count == 0


def test_the_method_repeats_from_the_published_values(prize, members):
    people = members(12)
    found = prize.prize_draw
    for person in people:
        draw.enter(person, found)
    result = draw.run(found, after_close(found))
    found.refresh_from_db()
    order = [p.pk for p in people]
    assert found.entries_count == 12 and found.entries_digest == draw.digest(order)
    assert draw.pick(found.seed, found.pk, 1, found.entries_digest, order) == result.member_id
    assert draw.run(found, after_close(found)) is None  # drawn once only


def test_decline_and_expiry_pass_the_prize_on(prize, members):
    people = members(12)
    found = prize.prize_draw
    for person in people:
        draw.enter(person, found)
    first = draw.run(found, after_close(found))
    assert draw.respond(first.member, first, accept=False, now=after_close(found)) == (True, "")
    second = DrawResult.objects.get(draw=found, round=2)
    assert second.member_id != first.member_id
    assert draw.run_due(second.expires_at + timedelta(minutes=1)) == 1
    third = DrawResult.objects.get(draw=found, round=3)
    assert third.member_id not in (first.member_id, second.member_id)
    draw.run_due(third.expires_at + timedelta(minutes=1))  # three rounds by default
    found.refresh_from_db()
    assert found.state == "unclaimed" and DrawResult.objects.filter(draw=found).count() == 3


def test_accept_makes_one_voucher_on_no_list(prize, members, shop):
    people = members(10)
    found = prize.prize_draw
    for person in people:
        draw.enter(person, found)
    won = draw.run(found, after_close(found))
    someone_else = next(p for p in people if p.pk != won.member_id)
    assert draw.respond(someone_else, won, accept=True) == (False, "not_yours")
    assert draw.respond(won.member, won, accept=True) == (True, "")
    won.refresh_from_db()
    found.refresh_from_db()
    assert won.state == "accepted" and found.state == "awarded"
    assert won.reservation.member_id == won.member_id
    assert Reservation.objects.count() == 1 and Offer.objects.count() == 1
    assert not ledger.audit()
    assert grant.listed(shop.country) == [] and prize.offer_id is None


def test_answers_after_the_time_are_refused(prize, members):
    people = members(10)
    found = prize.prize_draw
    for person in people:
        draw.enter(person, found)
    won = draw.run(found, after_close(found))
    late = won.expires_at + timedelta(minutes=1)
    assert draw.respond(won.member, won, accept=True, now=late) == (False, "expired")


def test_purge_keeps_the_count_and_fingerprint(prize, members):
    people = members(10)
    found = prize.prize_draw
    for person in people:
        draw.enter(person, found)
    won = draw.run(found, after_close(found))
    draw.respond(won.member, won, accept=True)
    found.refresh_from_db()
    assert draw.purge(after_close(found, days=29)) == 0
    assert draw.purge(after_close(found, days=31)) == 10
    found.refresh_from_db()
    assert found.entries_count == 10 and found.entries_digest and found.entries_deleted_at
    assert draw.entries_shown(found).state == "value"


def test_withdrawing_cancels_an_open_draw(prize, shop_owner):
    grant.stop(prize)
    assert Draw.objects.get().state == "cancelled"
