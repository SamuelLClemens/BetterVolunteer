"""Coordinator ratings: only the people who verified your hours can be rated, ratings are private (owners, admins and the coordinator read them, never a volunteer's name), and one public figure appears from five ratings."""

import pytest

from apps.orgs.models import Membership
from apps.orgs.services import RuleError
from apps.ratings import config, services
from apps.ratings.models import CoordinatorRating

from .conftest import many_volunteers, member_of, verified


def test_a_volunteer_can_rate_only_the_coordinators_who_verified_their_hours(
    org, volunteer, served, coordinator, admin_user, staff_user
):
    assert list(services.coordinators_of(volunteer, org)) == [coordinator]
    with pytest.raises(RuleError):
        services.rate_coordinator(volunteer, org, admin_user.pk, True)  # never verified anything
    rating = services.rate_coordinator(volunteer, org, coordinator.pk, True, " Kind ")
    assert (rating.approve, rating.note) == (True, "Kind")
    again = services.rate_coordinator(volunteer, org, coordinator.pk, False)
    assert again.pk == rating.pk and again.approve is False
    assert CoordinatorRating.objects.count() == 1
    assert services.my_ratings(volunteer, org)[coordinator.pk].approve is False


def test_a_coordinator_who_left_the_team_can_no_longer_be_rated(
    org, volunteer, served, coordinator
):
    Membership.objects.filter(org=org, user=coordinator).delete()
    assert list(services.coordinators_of(volunteer, org)) == []
    with pytest.raises(RuleError):
        services.rate_coordinator(volunteer, org, coordinator.pk, True)


def test_rating_needs_the_same_standing_as_reviewing(org, stranger, served, coordinator):
    with pytest.raises(RuleError):
        services.rate_coordinator(stranger, org, coordinator.pk, True)


def test_the_approval_share_stays_private_below_five_ratings(
    django_user_model, org, coordinator, owner
):
    assert config.min_public_ratings() == 5
    people = many_volunteers(django_user_model, org, coordinator, 5)
    for person in people[:4]:
        services.rate_coordinator(person, org, coordinator.pk, True)
    assert services.approval(org) is None
    services.rate_coordinator(people[4], org, coordinator.pk, False)
    assert services.approval(org) == {"percent": 80, "count": 5}


def test_no_public_figure_for_a_business_or_an_unapproved_page(django_user_model, org, coordinator):
    for person in many_volunteers(django_user_model, org, coordinator, 5):
        services.rate_coordinator(person, org, coordinator.pk, True)
    org.status = "closed"
    assert services.approval(org) is None


def test_who_reads_the_private_ratings(
    django_user_model, org, owner, admin_user, coordinator, staff_user
):
    people = many_volunteers(django_user_model, org, coordinator, 3)
    # a second coordinator verified one more hour, so there are two people to rate
    Membership.objects.filter(org=org, user=admin_user).update(role="coordinator")
    verified(people[0], org, admin_user, minutes=45)
    services.rate_coordinator(people[0], org, coordinator.pk, True, "Patient")
    services.rate_coordinator(people[1], org, coordinator.pk, False, "Late reply")
    services.rate_coordinator(people[0], org, admin_user.pk, True)

    everything = services.team_ratings(member_of(org, owner))
    assert {row["coordinator"] for row in everything} == {coordinator, admin_user}
    cora = next(row for row in everything if row["coordinator"] == coordinator)
    assert (cora["yes"], cora["total"], cora["percent"]) == (1, 2, 50)
    assert {item["note"] for item in cora["notes"]} == {"Patient", "Late reply"}
    assert all(set(item) == {"note", "at"} for item in cora["notes"])  # a note carries no volunteer

    own = services.team_ratings(member_of(org, coordinator))
    assert [row["coordinator"] for row in own] == [coordinator]
    assert services.team_ratings(member_of(org, staff_user)) == []


def test_an_admin_reads_every_rating_too(django_user_model, org, admin_user, coordinator):
    people = many_volunteers(django_user_model, org, coordinator, 1)
    services.rate_coordinator(people[0], org, coordinator.pk, True)
    assert len(services.team_ratings(member_of(org, admin_user))) == 1
