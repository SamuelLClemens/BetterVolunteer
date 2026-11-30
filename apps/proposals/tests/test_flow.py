"""The whole path of an event proposal (slice EV1): propose, accept, risk tick, join, QR-free geofence check-in, hours verified; 18+, caps, and the switch."""

import pytest
from django.urls import reverse

from apps.checkin import services as checkin
from apps.events import services as events
from apps.hours.models import HourEntry
from apps.orgs.services import RuleError
from apps.proposals import config, rules, services
from apps.proposals.models import Proposal

from .conftest import INSIDE, accepted, arrive, data, leave, member_of, propose

pytestmark = pytest.mark.django_db


def test_a_volunteer_proposal_becomes_an_ordinary_day_under_the_host(
    switch_on, adult, org, coordinator
):
    proposal = propose(adult, org)
    assert proposal.status == "pending" and proposal.host_text_version
    services.decide(member_of(org, coordinator), proposal, True)
    proposal.refresh_from_db()
    day = proposal.event
    assert proposal.status == "accepted" and day.org == org and day.created_by == coordinator
    assert events.find(adult, day.pk) == day


def test_a_decline_posts_nothing(switch_on, adult, org, coordinator):
    proposal = propose(adult, org)
    services.decide(member_of(org, coordinator), proposal, False)
    proposal.refresh_from_db()
    assert proposal.status == "declined" and proposal.event is None


def test_only_a_runner_of_the_host_decides(switch_on, adult, org, other_org, owner, staff_user):
    proposal = propose(adult, org)
    with pytest.raises(RuleError):
        services.decide(member_of(org, staff_user), proposal, True)
    other = member_of(other_org, other_org.memberships.first().user)
    with pytest.raises(RuleError):
        services.decide(other, proposal, True)
    assert Proposal.objects.get(pk=proposal.pk).status == "pending"


def test_a_volunteer_must_be_an_active_adult(switch_on, volunteer, org):
    with pytest.raises(RuleError, match="18"):
        propose(volunteer, org)
    volunteer.adult_confirmed_at = volunteer.date_joined
    volunteer.save()
    with pytest.raises(RuleError, match="Active"):
        propose(volunteer, org)


def test_a_listed_business_proposes_without_the_active_rule(switch_on, business, stranger, org):
    proposal = services.submit(stranger, org, data(), "Sam Shop", business=business)
    assert proposal.business == business


def test_nobody_proposes_for_a_business_they_do_not_run(switch_on, adult, business, org):
    with pytest.raises(RuleError, match="business"):
        services.submit(adult, org, data(), "Vera", business=business)


def test_only_a_claimed_nonprofit_hosts(switch_on, adult, business):
    with pytest.raises(RuleError, match="claimed nonprofit"):
        propose(adult, business)


def test_the_number_of_waiting_proposals_is_capped(switch_on, adult, org, monkeypatch):
    monkeypatch.setattr(config, "max_open", lambda: 2)
    propose(adult, org)
    propose(adult, org, title="Second")
    with pytest.raises(RuleError, match="2 proposals"):
        propose(adult, org, title="Third")


def test_the_day_must_leave_the_host_time_to_answer(switch_on, adult, org):
    from datetime import timedelta

    from django.utils import timezone

    soon = timezone.now() + timedelta(hours=5)
    with pytest.raises(RuleError, match="later"):
        propose(adult, org, starts_at=soon, ends_at=soon + timedelta(hours=2))


def test_joining_asks_for_the_risk_tick_and_for_18_plus(
    switch_on, adult, second_volunteer, org, coordinator
):
    day = accepted(adult, org, member_of(org, coordinator))
    with pytest.raises(RuleError, match="risk statement"):
        events.join(adult, day)
    services.accept_risk(adult, day)
    events.join(adult, day)
    assert day.signups.filter(user=adult).exists()
    with pytest.raises(RuleError, match="18"):  # a person who never confirmed 18+
        services.accept_risk(second_volunteer, day)


def test_the_path_from_proposal_to_verified_hours(switch_on, adult, org, coordinator):
    from datetime import timedelta

    from django.utils import timezone

    day = accepted(adult, org, member_of(org, coordinator))
    start = timezone.now() - timedelta(hours=2)
    day.starts_at, day.ends_at = start, start + timedelta(hours=3)
    day.save()
    services.accept_risk(adult, day)
    events.join(adult, day)
    before = HourEntry.objects.filter(user=adult, status="verified").count()
    arrive(adult, day, INSIDE)
    done = leave(adult, day, INSIDE)
    assert done.outcome == "verified" and done.in_inside is True
    assert HourEntry.objects.filter(user=adult, status="verified").count() == before + 1
    assert checkin.state_for(adult, day).kind in ("done", "closed", "ready")


def test_a_flagged_proposed_day_goes_to_the_coordinator_queue(switch_on, adult, org, coordinator):
    from datetime import timedelta

    from django.utils import timezone

    from apps.checkin.tests.conftest import OUTSIDE

    day = accepted(adult, org, member_of(org, coordinator))
    start = timezone.now() - timedelta(hours=2)
    day.starts_at, day.ends_at = start, start + timedelta(hours=3)
    day.save()
    services.accept_risk(adult, day)
    events.join(adult, day)
    arrive(adult, day, OUTSIDE)
    mine = leave(adult, day, OUTSIDE)
    assert mine.entry.status == "pending"


def test_with_the_switch_off_nothing_is_asked(adult, org, coordinator, monkeypatch):
    monkeypatch.setattr(config, "enabled", lambda: True)
    day = accepted(adult, org, member_of(org, coordinator))
    monkeypatch.setattr(config, "enabled", lambda: False)
    assert rules.risk_needed(day) is False
    events.join(adult, day)  # no tick asked
    assert day.signups.filter(user=adult).exists()


def test_a_day_without_a_proposal_is_never_asked_anything(switch_on, volunteer, org):
    from apps.events.tests.conftest import make_day

    plain = make_day(org)
    assert rules.risk_needed(plain) is False
    events.join(volunteer, plain)
    assert events.find(volunteer, plain.pk) == plain
    assert plain in events.listed()


def test_every_new_url_is_closed_while_the_switch_is_off(client, adult, org):
    client.force_login(adult)
    for name, args in (
        ("proposals:propose", ()),
        ("proposals:mine", ()),
        ("proposals:queue", (org.slug,)),
    ):
        assert client.get(reverse(name, args=args)).status_code == 404, name
    for name in ("proposals:accept_risk", "proposals:report"):
        assert client.post(reverse(name, args=(1,))).status_code == 404, name
