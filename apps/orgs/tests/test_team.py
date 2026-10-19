"""Team tests: invitations, accepting, roles, removal and leaving, who may do each, and the last owner."""

import pytest

from apps.orgs import services
from apps.orgs.models import Membership, TeamInvite

from .conftest import url


def act(client, org, **data):
    return client.post(url("team", org), data)


def role_of(user, org):
    return Membership.objects.get(user=user, org=org).role


def test_owners_invite_by_email_and_the_answer_never_reveals_accounts(client, org, owner, stranger):
    client.force_login(owner)
    saved = "Invitation saved. They see it when they log in with that address."
    for email in ("new.person@example.com", stranger.email):  # one without an account, one with
        response = client.post(
            url("team", org),
            {"action": "invite", "email": email, "role": "coordinator"},
            follow=True,
        )
        assert saved in response.content.decode()  # the same answer either way
    emails = set(TeamInvite.objects.values_list("email", flat=True))
    assert emails == {"new.person@example.com", stranger.email}
    assert "new.person@example.com" in client.get(url("team", org)).content.decode()


def test_an_invitation_bad_email_shows_inline_and_a_team_member_cannot_be_invited_twice(
    client, org, owner, staff_user
):
    client.force_login(owner)
    assert (
        'class="errorlist"'
        in act(client, org, action="invite", email="nope", role="staff").content.decode()
    )
    act(client, org, action="invite", email=staff_user.email, role="admin")
    assert not TeamInvite.objects.exists()


def test_admins_invite_only_coordinators_and_staff(client, org, admin_user):
    client.force_login(admin_user)
    act(client, org, action="invite", email="a@example.com", role="owner")
    act(client, org, action="invite", email="b@example.com", role="admin")
    act(client, org, action="invite", email="c@example.com", role="coordinator")
    assert list(TeamInvite.objects.values_list("email", flat=True)) == ["c@example.com"]


@pytest.mark.parametrize("user", ["coordinator", "staff_user"])
def test_coordinators_and_staff_cannot_manage_the_team(client, org, request, user, staff_user):
    client.force_login(request.getfixturevalue(user))
    assert act(client, org, action="invite", email="x@example.com", role="staff").status_code == 403
    assert (
        act(
            client, org, action="remove", member=Membership.objects.get(user=staff_user).pk
        ).status_code
        == 403
    )
    assert (
        act(
            client,
            org,
            action="role",
            member=Membership.objects.get(user=staff_user).pk,
            role="admin",
        ).status_code
        == 403
    )
    assert not TeamInvite.objects.exists() and Membership.objects.filter(user=staff_user).exists()


def test_the_invited_person_accepts_from_home_and_only_they_can(
    client, org, owner, stranger, django_user_model
):
    services.invite(Membership.objects.get(user=owner), "NewPerson@Example.com", "coordinator")
    invitee = django_user_model.objects.create_user("newperson@example.com", display_name="Nina")
    invite = TeamInvite.objects.get()
    client.force_login(stranger)  # a different address cannot see or accept it
    assert client.post(f"/en/invitations/{invite.pk}/", {"action": "accept"}).status_code == 404
    client.force_login(invitee)
    assert "City Shelter" in client.get("/en/home/").content.decode()
    response = client.post(f"/en/invitations/{invite.pk}/", {"action": "accept"})
    assert response["Location"] == url("dashboard", org)
    assert role_of(invitee, org) == "coordinator" and not TeamInvite.objects.exists()


def test_declining_removes_the_invitation(client, org, owner, stranger):
    services.invite(Membership.objects.get(user=owner), stranger.email, "staff")
    client.force_login(stranger)
    client.post(f"/en/invitations/{TeamInvite.objects.get().pk}/", {"action": "decline"})
    assert not TeamInvite.objects.exists() and not Membership.objects.filter(user=stranger).exists()


def test_invitations_need_a_login_and_a_post(client, org):
    assert client.post("/en/invitations/1/", {"action": "accept"})["Location"].startswith(
        "/en/login/"
    )
    assert client.get("/en/invitations/1/").status_code == 405


def test_managers_cancel_invitations(client, org, owner):
    services.invite(Membership.objects.get(user=owner), "x@example.com", "staff")
    client.force_login(owner)
    act(client, org, action="cancel", invite=TeamInvite.objects.get().pk)
    assert not TeamInvite.objects.exists()


def test_owners_change_any_role_admins_only_below_themselves(
    client, org, owner, admin_user, coordinator, staff_user
):
    client.force_login(owner)
    act(
        client,
        org,
        action="role",
        member=Membership.objects.get(user=admin_user).pk,
        role="coordinator",
    )
    assert role_of(admin_user, org) == "coordinator"
    act(client, org, action="role", member=Membership.objects.get(user=admin_user).pk, role="admin")
    client.force_login(admin_user)
    act(
        client,
        org,
        action="role",
        member=Membership.objects.get(user=staff_user).pk,
        role="coordinator",
    )
    assert role_of(staff_user, org) == "coordinator"
    act(
        client, org, action="role", member=Membership.objects.get(user=coordinator).pk, role="admin"
    )  # too high
    act(
        client, org, action="role", member=Membership.objects.get(user=owner).pk, role="staff"
    )  # not theirs to change
    assert role_of(coordinator, org) == "coordinator" and role_of(owner, org) == "owner"


def test_the_last_owner_cannot_be_demoted_removed_or_leave(client, org, owner, admin_user):
    mine = Membership.objects.get(user=owner)
    client.force_login(owner)
    for data in (
        {"action": "role", "member": mine.pk, "role": "admin"},
        {"action": "remove", "member": mine.pk},
        {"action": "leave"},
    ):
        act(client, org, **data)
    assert role_of(owner, org) == "owner"
    act(client, org, action="role", member=Membership.objects.get(user=admin_user).pk, role="owner")
    act(client, org, action="leave")  # now there is a second owner
    assert not Membership.objects.filter(user=owner).exists()


def test_admins_remove_staff_but_not_owners_and_anyone_may_leave(
    client, org, owner, admin_user, staff_user
):
    client.force_login(admin_user)
    act(client, org, action="remove", member=Membership.objects.get(user=owner).pk)
    assert Membership.objects.filter(user=owner).exists()
    act(client, org, action="remove", member=Membership.objects.get(user=staff_user).pk)
    assert not Membership.objects.filter(user=staff_user).exists()
    assert act(client, org, action="leave")["Location"] == "/en/home/"
    assert not Membership.objects.filter(user=admin_user).exists()


def test_rows_from_another_organization_are_never_touched(client, org, other_org, owner, stranger):
    other = Membership.objects.get(user=stranger)
    client.force_login(owner)
    assert act(client, org, action="remove", member=other.pk).status_code == 404
    assert act(client, org, action="remove", member="abc").status_code == 404
    assert Membership.objects.filter(pk=other.pk).exists()


def test_the_team_page_offers_each_person_only_what_their_role_allows(client, org, admin_user):
    client.force_login(admin_user)
    html = client.get(url("team", org)).content.decode()
    assert (
        html.count("Change role") == 2 and html.count(">Remove<") == 2
    )  # coordinator and staff, not owner or self
    assert "Leave the team" in html and "Invite someone" in html


def test_the_invite_form_defaults_to_the_least_access(client, org, owner):
    client.force_login(owner)
    assert '<option value="staff" selected>' in client.get(url("team", org)).content.decode()
