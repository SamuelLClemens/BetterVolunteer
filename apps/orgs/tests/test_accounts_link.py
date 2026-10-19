"""Tests for how organizations meet accounts: where people start, deleting an account, and the data export."""

import json

from apps.accounts import services as accounts
from apps.orgs import services
from apps.orgs.models import Membership, Organization, TeamInvite

from .conftest import url


def test_people_who_joined_as_an_organization_start_on_its_dashboard(client, org, owner):
    owner.start = "nonprofit"
    owner.save()
    client.force_login(owner)
    assert client.get("/en/")["Location"] == url("dashboard", org)


def test_volunteers_and_organizers_without_one_start_at_home(client, org, owner, stranger):
    owner.start = "member"  # volunteers who also run an organization still start at home
    owner.save()
    assert accounts.start_url(owner) == "/en/home/"
    stranger.start = "business"  # their business has not been registered yet
    stranger.save()
    assert accounts.start_url(stranger) == "/en/home/"
    assert accounts.after_join_url(stranger) == "/en/o/new/?kind=business"


def test_the_account_menu_lists_organizations_the_person_runs(client, org, staff_user):
    client.force_login(staff_user)
    assert "Manage City Shelter" in client.get("/en/home/").content.decode()


def test_deleting_the_only_owner_hands_the_organization_to_the_next_person(
    org, owner, admin_user, coordinator
):
    owner.delete()
    assert (
        Membership.objects.get(org=org, user=admin_user).role == "owner"
    )  # admins come before coordinators
    assert Membership.objects.get(org=org, user=coordinator).role == "coordinator"


def test_deleting_the_last_person_closes_the_organization_and_drops_their_invitations(
    stranger, other_org
):
    TeamInvite.objects.create(org=other_org, email=stranger.email, role="staff")
    stranger.delete()
    other_org.refresh_from_db()
    assert other_org.status == "closed" and not TeamInvite.objects.exists()
    assert Organization.objects.filter(pk=other_org.pk).exists()


def test_the_data_export_lists_teams_and_invitations(org, owner, stranger):
    services.invite(Membership.objects.get(user=owner), stranger.email, "staff")
    data = json.loads(json.dumps(accounts.export_data(owner)))
    assert data["organizations"]["teams"][0]["role"] == "owner"
    assert accounts.export_data(stranger)["organizations"]["invitations"] == [
        {"organization": "City Shelter", "role": "staff"}
    ]
