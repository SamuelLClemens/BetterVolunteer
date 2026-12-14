"""Public page tests: an approved organization is visible to everyone, the others only to their own team."""

import pytest

from apps.orgs import services

from .conftest import url


def test_an_approved_page_is_visible_without_an_account(client, org):
    response = client.get(url("page", org))
    html = response.content.decode()
    assert response.status_code == 200
    assert (
        "City Shelter" in html
        and "Beds and meals" in html
        and "<bdi>Austin</bdi>, United States" in html
    )
    assert "Open the dashboard" not in html
    assert "for-nonprofits" in html


def test_a_business_page_has_its_own_tone_and_empty_state(client, other_org):
    html = client.get(url("page", other_org)).content.decode()
    assert "for-businesses" in html and "No rewards are on offer yet" in html


def test_the_team_sees_a_manage_button_on_the_public_page(client, org, staff_user):
    client.force_login(staff_user)
    assert "Open the dashboard" in client.get(url("page", org)).content.decode()


@pytest.mark.parametrize("status", ["pending", "rejected", "closed"])
def test_other_states_are_hidden_from_everyone_but_the_team(client, org, owner, stranger, status):
    services.review(org, status, None, "Please add a website.")
    assert client.get(url("page", org)).status_code == 404
    client.force_login(stranger)
    assert client.get(url("page", org)).status_code == 404
    client.force_login(owner)
    response = client.get(url("page", org))
    assert response.status_code == 200
    assert "Only your team can see this page" in response.content.decode()


def test_unknown_pages_are_404_and_the_page_is_read_only(client, org):
    assert client.get("/en/o/nobody/").status_code == 404
    assert client.post(url("page", org)).status_code == 405


def test_what_people_type_is_escaped_and_links_do_not_pass_trust(client, org):
    org.description = "<script>alert(1)</script>"
    org.website = "https://example.org/about"
    org.save()
    html = client.get(url("page", org)).content.decode()
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
    assert 'rel="nofollow ugc noopener noreferrer"' in html


def test_hebrew_pages_lay_out_right_to_left(client, org):
    html = client.get(url("page", org).replace("/en/", "/he/")).content.decode()
    assert 'dir="rtl"' in html and 'lang="he"' in html


@pytest.mark.django_db
def test_a_page_with_days_leads_with_one_filled_jump_to_them(client, org):
    """BV-UI9: a visitor's first screen on a nonprofit with upcoming days has one filled action."""
    from apps.events.tests.conftest import make_day

    html = client.get(url("page", org)).content.decode()
    assert 'href="#days-title"' not in html
    make_day(org, title="Pantry shift")
    html = client.get(url("page", org)).content.decode()
    assert '<a class="btn btn-primary" href="#days-title">' in html and 'id="days-title"' in html
