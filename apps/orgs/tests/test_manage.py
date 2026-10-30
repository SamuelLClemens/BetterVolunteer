"""Manage page tests: anonymous, other-organization and team access to the dashboard and page editor, and the navigation context."""

import pytest

from .conftest import url


def test_the_dashboard_needs_an_account(client, org):
    response = client.get(url("dashboard", org))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/?next=")


def test_another_organizations_people_see_nothing_here(client, org, other_org, stranger):
    client.force_login(stranger)  # owns other_org, not this one
    for name in ("dashboard", "team", "edit"):
        assert client.get(url(name, org)).status_code == 404


@pytest.mark.parametrize("user", ["owner", "admin_user", "coordinator", "staff_user"])
def test_every_role_reaches_the_dashboard_and_the_team(client, org, request, user):
    client.force_login(request.getfixturevalue(user))
    assert client.get(url("dashboard", org)).status_code == 200
    assert client.get(url("team", org)).status_code == 200


def test_manage_views_set_the_organization_that_drives_navigation(
    client, org, other_org, owner, stranger
):
    client.force_login(owner)
    response = client.get(url("dashboard", org))
    assert response.wsgi_request.org == org
    assert [str(entry["label"]) for entry in response.context["nav_bar"]] == [
        "Dashboard",
        "Events",  # volunteer days are built in C4
        "Verify",  # hours are built in C6
        "Volunteers",  # endorsements and ratings are built in C8
        "Profile",
    ]
    assert "no-store" in response["Cache-Control"]  # private pages are never cached
    client.force_login(stranger)  # a business: Dashboard, Offers and Scan (G3), Team, Profile
    labels = [str(e["label"]) for e in client.get(url("dashboard", other_org)).context["nav_bar"]]
    assert labels == ["Dashboard", "Offers", "Scan", "Team", "Profile"]


def test_the_dashboard_explains_a_pending_organization(client, org, owner):
    org.status = "pending"
    org.save()
    client.force_login(owner)
    html = client.get(url("dashboard", org)).content.decode()
    assert "Waiting for approval" in html and "Review your page" in html


def test_owners_and_admins_edit_the_page(client, org, admin_user):
    client.force_login(admin_user)
    form = {
        "name": "City Shelter",
        "summary": "Meals for all",
        "description": "",
        "country": "US",
        "city": "Dallas",
        "website": "",
    }
    response = client.post(url("edit", org), form)
    assert response.status_code == 302
    org.refresh_from_db()
    assert org.summary == "Meals for all" and org.city == "Dallas" and org.slug == "city-shelter"


def test_the_editor_shows_inline_errors_and_keeps_the_slug_when_renamed(client, org, owner):
    client.force_login(owner)
    bad = client.post(url("edit", org), {"name": "", "country": "US"})
    assert bad.status_code == 200 and 'class="errorlist"' in bad.content.decode()
    client.post(url("edit", org), {"name": "Renamed", "country": "US"})
    org.refresh_from_db()
    assert org.name == "Renamed" and org.slug == "city-shelter"


@pytest.mark.parametrize("user", ["coordinator", "staff_user"])
def test_other_roles_see_the_page_but_cannot_change_it(client, org, request, user):
    client.force_login(request.getfixturevalue(user))
    html = client.get(url("edit", org)).content.decode()
    assert (
        "Only owners and admins can change this page." in html and '<form class="form"' not in html
    )
    assert client.post(url("edit", org), {"name": "Hijacked", "country": "US"}).status_code == 403
    org.refresh_from_db()
    assert org.name == "City Shelter"
