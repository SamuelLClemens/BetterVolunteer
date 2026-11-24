"""Referral partners and nominations (G6): only owners and admins of an approved nonprofit that staff made a partner may nominate; the answer to a request never tells the partner whether an address belongs to a member; a nomination counts only once the member accepts and lasts about six months; a refusal or a stop is final for that partner; an unanswered request lapses; and no reason, address or note is stored anywhere."""

from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from apps.benefits import referral
from apps.benefits.models import Nomination, ReferralPartner

from .conftest import NOON

pytestmark = pytest.mark.django_db
DAY = timedelta(days=1)


def test_only_owners_and_admins_of_a_partner_may_nominate(
    partner, org, owner, admin_user, coordinator, staff_user, stranger, shop
):
    assert referral.may_nominate(owner, org) and referral.may_nominate(admin_user, org)
    assert not any(referral.may_nominate(u, org) for u in (coordinator, staff_user, stranger))
    with pytest.raises(ValidationError):
        ReferralPartner(org=shop).clean()  # a business cannot be a partner
    partner.ended_at = NOON
    partner.save()
    assert not referral.may_nominate(owner, org)  # the role ended


def test_a_nonprofit_staff_did_not_make_a_partner_cannot_nominate(org, owner, members):
    (vera,) = members(1)
    assert not referral.may_nominate(owner, org)
    with pytest.raises(PermissionDenied):
        referral.offer(owner, org, vera.email, NOON)


def test_a_request_is_made_for_a_member_and_only_a_bad_address_is_refused(
    partner, org, owner, admin_user, coordinator, members
):
    (vera,) = members(1)
    referral.offer(owner, org, f"  {vera.email.upper()} ", NOON)  # any case, spaces ignored
    row = Nomination.objects.get()
    assert (row.member, row.state, row.expires_at) == (vera, "offered", NOON + 30 * DAY)
    referral.offer(owner, org, "nobody@example.com", NOON)  # no member: the same silence
    referral.offer(owner, org, admin_user.email, NOON)  # a person on the team: the same silence
    referral.offer(owner, org, vera.email, NOON)  # asked twice: still one request
    assert Nomination.objects.count() == 1
    with pytest.raises(referral.Refused):
        referral.offer(owner, org, "not an address", NOON)
    with pytest.raises(PermissionDenied):
        referral.offer(coordinator, org, vera.email, NOON)


def test_a_partner_with_many_requests_waiting_is_asked_to_wait(
    partner, org, owner, members, switch
):
    switch(enabled=True, pool_enabled=True, open_limit=2)
    first, second, third = members(3)
    for person in (first, second):
        referral.offer(owner, org, person.email, NOON)
    with pytest.raises(referral.Refused):
        referral.offer(owner, org, third.email, NOON)
    referral.respond(first, Nomination.objects.get(member=first), "decline", NOON)
    referral.offer(owner, org, third.email, NOON)  # one was answered, so there is room
    assert Nomination.objects.filter(member=third).exists()


def test_priority_starts_when_the_member_accepts_and_lasts_about_six_months(
    partner, org, owner, members
):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email, NOON)
    row = Nomination.objects.get()
    assert referral.priority_ids(NOON) == set() and referral.waiting_for(vera, NOON) == [row]
    done = referral.respond(vera, row, "accept", NOON)
    assert (done.state, done.expires_at) == ("active", NOON + 183 * DAY)
    assert referral.priority_ids(NOON + 182 * DAY) == {vera.pk}
    assert referral.is_priority(vera, NOON) and referral.active_for(vera, NOON) == [done]
    assert referral.priority_ids(NOON + 183 * DAY) == set()  # it ends by itself


@pytest.mark.parametrize("answer", ["decline", "stop"])
def test_a_refusal_or_a_stop_is_final_for_that_partner(partner, org, owner, members, answer):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email, NOON)
    row = Nomination.objects.get()
    if answer == "stop":
        referral.respond(vera, row, "accept", NOON)
    assert referral.respond(vera, row, answer, NOON).state == "declined"
    referral.offer(owner, org, vera.email, NOON + 400 * DAY)  # the partner asks again: nothing
    row.refresh_from_db()
    assert row.state == "declined" and referral.waiting_for(vera, NOON + 400 * DAY) == []
    with pytest.raises(referral.Refused):
        referral.respond(vera, row, "accept", NOON)


def test_an_unanswered_request_lapses_and_the_partner_may_ask_again(partner, org, owner, members):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email, NOON)
    row = Nomination.objects.get()
    later = NOON + 31 * DAY
    assert referral.waiting_for(vera, later) == []
    with pytest.raises(referral.Refused):
        referral.respond(vera, row, "accept", later)
    referral.offer(owner, org, vera.email, later)
    row.refresh_from_db()
    assert (row.state, row.expires_at) == ("offered", later + 30 * DAY)


def test_a_partner_ends_a_nomination_and_may_ask_again_later(
    partner, org, owner, coordinator, members
):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email, NOON)
    row = referral.respond(vera, Nomination.objects.get(), "accept", NOON)
    with pytest.raises(PermissionDenied):
        referral.end(coordinator, org, row)
    assert referral.end(owner, org, row).state == "ended"
    assert not referral.is_priority(vera, NOON)
    referral.offer(owner, org, vera.email, NOON)
    row.refresh_from_db()
    assert row.state == "offered"


def test_a_member_answers_only_their_own_nominations(partner, org, owner, members):
    vera, walt = members(2)
    referral.offer(owner, org, vera.email, NOON)
    with pytest.raises(Nomination.DoesNotExist):
        referral.respond(walt, Nomination.objects.get(), "accept", NOON)


def test_priority_stops_when_the_partner_role_ends_or_the_nonprofit_closes(
    partner, org, owner, members
):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email, NOON)
    referral.respond(vera, Nomination.objects.get(), "accept", NOON)
    assert referral.is_priority(vera, NOON)
    partner.ended_at = NOON
    partner.save()
    assert not referral.is_priority(vera, NOON)
    partner.ended_at = None
    partner.save()
    org.status = "closed"
    org.save()
    assert not referral.is_priority(vera, NOON)


def test_a_nomination_holds_nothing_but_the_member_the_partner_the_state_and_the_end(
    members, django_user_model
):
    kept = {field.name for field in Nomination._meta.get_fields()}
    assert kept == {"id", "member", "partner", "state", "expires_at"}  # no reason, note or address
    assert {f.name for f in ReferralPartner._meta.get_fields()} == {
        "id",
        "org",
        "granted_by",
        "since",
        "ended_at",
    }


def test_deleting_the_members_account_deletes_their_nominations(partner, org, owner, members):
    (vera,) = members(1)
    referral.offer(owner, org, vera.email, NOON)
    vera.delete()
    assert Nomination.objects.count() == 0
