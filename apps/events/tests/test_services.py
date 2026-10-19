"""Volunteer day rules tests: who may post, change and cancel, who may join and leave, and what each person may see."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from apps.accounts import services as accounts
from apps.events import services
from apps.events.models import SignUp
from apps.orgs import services as orgs
from apps.orgs.models import Membership
from apps.orgs.services import RuleError

from .conftest import FAR, make_day

DATA = {
    "title": "Garden day",
    "description": "",
    "starts_at": FAR,
    "ends_at": FAR + timedelta(hours=2),
    "timezone": "UTC",
    "venue_name": "Plot 4",
    "address": "2 Elm Road",
    "city": "",
    "country": "US",
    "latitude": 30.1,
    "longitude": -97.7,
    "radius_m": 100,
    "capacity": None,
}


def mine(user, org):
    return Membership.objects.get(user=user, org=org)


@pytest.mark.parametrize("who", ["owner", "admin_user", "coordinator"])
def test_owners_admins_and_coordinators_post_days(org, request, who):
    event = services.create(mine(request.getfixturevalue(who), org), DATA, ["food", "arts"])
    assert event.org == org
    assert sorted(event.cause_slugs) == ["arts", "food"]


def test_staff_may_not_post_or_change(org, staff_user, day):
    with pytest.raises(RuleError):
        services.create(mine(staff_user, org), DATA, [])
    with pytest.raises(RuleError):
        services.update(mine(staff_user, org), day, DATA, [])
    with pytest.raises(RuleError):
        services.cancel(mine(staff_user, org), day)


def test_another_organization_cannot_change_a_day(org, rival, day):
    other = Membership.objects.get(org=rival, role="owner")
    with pytest.raises(RuleError):
        services.update(other, day, DATA, [])
    with pytest.raises(RuleError):
        services.cancel(other, day)


def test_only_approved_nonprofits_post_days(pending_org, other_org):
    with pytest.raises(RuleError):
        services.create(Membership.objects.get(org=pending_org), DATA, [])
    with pytest.raises(RuleError):  # a business sponsors days later (D5)
        services.create(Membership.objects.get(org=other_org), DATA, [])


def test_an_organization_has_a_limit_of_upcoming_days(org, owner, monkeypatch):
    monkeypatch.setattr(services, "MAX_UPCOMING_PER_ORG", 1)
    services.create(mine(owner, org), DATA, [])
    with pytest.raises(RuleError):
        services.create(mine(owner, org), DATA, [])


def test_places_cannot_drop_below_the_people_signed_up(
    org, owner, day, volunteer, second_volunteer
):
    services.join(volunteer, day)
    services.join(second_volunteer, day)
    with pytest.raises(RuleError):
        services.update(mine(owner, org), day, {**DATA, "capacity": 1}, [])
    services.update(mine(owner, org), day, {**DATA, "capacity": 2}, ["food"])
    day.refresh_from_db()
    assert day.capacity == 2 and day.cause_slugs == ["food"]


def test_a_day_that_ended_cannot_change(org, owner):
    gone = make_day(org, starts_at=timezone.now() - timedelta(days=2))
    with pytest.raises(RuleError):
        services.update(mine(owner, org), gone, DATA, [])
    with pytest.raises(RuleError):
        services.cancel(mine(owner, org), gone)


def test_cancelling_keeps_the_day_and_closes_it_to_joining(org, owner, day, volunteer):
    services.cancel(mine(owner, org), day)
    day.refresh_from_db()
    assert day.is_cancelled
    with pytest.raises(RuleError):
        services.join(volunteer, day)


def test_joining_twice_signs_up_once(day, volunteer):
    services.join(volunteer, day)
    services.join(volunteer, day)
    assert SignUp.objects.filter(event=day).count() == 1


def test_a_full_day_refuses_and_leaving_frees_a_place(org, volunteer, second_volunteer):
    day = make_day(org, capacity=1)
    services.join(volunteer, day)
    with pytest.raises(RuleError):
        services.join(second_volunteer, day)
    services.leave(volunteer, day)
    services.join(second_volunteer, day)
    assert SignUp.objects.get(event=day).user == second_volunteer


def test_a_finished_day_refuses_joining(org, volunteer):
    with pytest.raises(RuleError):
        services.join(volunteer, make_day(org, starts_at=timezone.now() - timedelta(days=1)))


def test_a_person_has_a_limit_of_upcoming_sign_ups(org, volunteer, monkeypatch):
    monkeypatch.setattr(services, "MAX_UPCOMING_SIGNUPS", 1)
    services.join(volunteer, make_day(org))
    with pytest.raises(RuleError):
        services.join(volunteer, make_day(org, title="Second"))


def test_leaving_is_for_days_that_have_not_started(org, volunteer):
    started = make_day(
        org,
        starts_at=timezone.now() - timedelta(hours=1),
        ends_at=timezone.now() + timedelta(hours=2),
    )
    services.join(volunteer, started)
    with pytest.raises(RuleError):
        services.leave(volunteer, started)


def test_hidden_days_are_found_only_by_their_own_team(pending_org, day, volunteer):
    hidden = make_day(pending_org)
    assert services.find(AnonymousUser(), day.pk) == day
    assert services.find(volunteer, hidden.pk) is None
    assert services.find(AnonymousUser(), hidden.pk) is None
    assert services.find(pending_org.memberships.first().user, hidden.pk) == hidden


def test_the_calendar_groups_days_by_the_venues_clock(org):
    late = make_day(org, starts_at=FAR.replace(month=5, day=31, hour=22, minute=30))
    assert services.month_days(None, 2035, 5, False) == []
    june = services.month_days(None, 2035, 6, False)
    assert [(day.isoformat(), [e.pk for e in found]) for day, found in june] == [
        ("2035-06-01", [late.pk])
    ]


def test_the_data_export_lists_joined_days(org, day, volunteer, stranger):
    services.join(volunteer, day)
    data = accounts.export_data(volunteer)["volunteer_days"]
    assert [d["title"] for d in data] == ["Pantry shift"]
    assert accounts.export_data(stranger)["volunteer_days"] == []
    assert orgs.role_of(volunteer, org) is None
