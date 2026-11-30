"""Messages and invitations (TL1, DRAFT caps behind the switches): a business's day counts every attempt, a member receives a weekly number of invitations at most, a block or our team's hiding keeps a send undelivered without telling the sender, and the messaging rules (its switch, a proved email) hold."""

import pytest

from apps.messaging.models import Block
from apps.talent import contact
from apps.talent.models import Contact

from .conftest import opt_in, proved


def test_a_business_day_counts_every_attempt_even_a_blocked_one(
    member, employer, other_org, switches, messaging_on
):
    switches(employer_search_enabled=True, employer_messages_per_day=2)
    row = opt_in(member, work=True)
    Block.objects.create(blocker=member, blocked=employer)
    first = contact.send(employer, other_org, "employer", row.ref, "Hello")
    second = contact.send(employer, other_org, "employer", row.ref, "Hello again")
    assert not first.delivered and not second.delivered  # the sender is told nothing
    with pytest.raises(contact.TooMany):
        contact.send(employer, other_org, "employer", row.ref, "Third")
    assert list(contact.received(member)) == []


def test_a_member_receives_a_weekly_number_of_invitations_at_most(
    member, recruiter, owner, org, switches, messaging_on
):
    switches(nonprofit_search_enabled=True, invitations_per_week=1)
    row = opt_in(member, nonprofits=True)
    sent = contact.send(recruiter, org, "nonprofit", row.ref, "Join us", role="Driver")
    assert sent.delivered and sent.kind == Contact.INVITATION
    with pytest.raises(contact.TooMany):
        contact.send(proved(owner), org, "nonprofit", row.ref, "Join us too", role="Cook")


def test_an_invitation_names_a_role_and_a_message_is_never_empty(
    member, recruiter, employer, org, other_org, both_on, messaging_on
):
    row = opt_in(member, work=True, nonprofits=True)
    with pytest.raises(contact.Refused):
        contact.send(recruiter, org, "nonprofit", row.ref, "Join us", role="")
    with pytest.raises(contact.Refused):
        contact.send(employer, other_org, "employer", row.ref, "   ")


def test_nobody_is_reached_without_messaging_a_proved_email_or_an_open_flag(
    member, recruiter, employer, cafe_staff, org, other_org, both_on, messaging_on, monkeypatch
):
    row = opt_in(member, work=True)
    with pytest.raises(contact.NotFound):  # open to work, not to nonprofits
        contact.send(recruiter, org, "nonprofit", row.ref, "Join us", role="Cook")
    old = row.ref
    opt_in(member)
    with pytest.raises(contact.NotFound):  # the flag is off and the reference is gone
        contact.send(employer, other_org, "employer", old, "Hello")
    row = opt_in(member, work=True)
    employer.emailaddress_set.update(verified=False)
    with pytest.raises(contact.NotFound):
        contact.send(employer, other_org, "employer", row.ref, "Hello")
    assert not Contact.objects.exists()


def test_a_minor_is_never_reached(member, employer, other_org, both_on, messaging_on, monkeypatch):
    from apps.quests import minors

    row = opt_in(member, work=True)
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == member.pk)
    with pytest.raises(contact.NotFound):
        contact.send(employer, other_org, "employer", row.ref, "Hello")
