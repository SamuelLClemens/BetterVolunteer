"""A nonprofit's public page and dashboard (slice NP3): the Services section shows each listing under its marking line while the switch is on, for an approved nonprofit only; the team's link on the dashboard; nothing at all changes while the switch is off."""

import pytest
from django.urls import reverse

from .conftest import make_service

pytestmark = pytest.mark.django_db


def page_of(client, nonprofit):
    return client.get(reverse("orgs:page", kwargs={"org": nonprofit.slug}))


def dashboard_of(client, nonprofit):
    return client.get(reverse("orgs:dashboard", kwargs={"org": nonprofit.slug})).content.decode()


def test_the_page_has_no_services_section_and_loads_no_stylesheet_while_the_switch_is_off(
    client, org
):
    make_service(org)
    page = page_of(client, org).content.decode()
    assert "help-title" not in page and "Weekly food pantry" not in page
    assert "gethelp.css" not in page


def test_the_page_lists_each_service_under_its_marking_line(client, help_switch, org):
    help_switch(services_enabled=True)
    make_service(
        org, name="Legal clinic", need="legal", eligibility="Anyone who lives in the county."
    )
    make_service(org, name="Hot meals", need="food", languages=["en", "es"])
    page = page_of(client, org).content.decode()
    assert '<h2 id="help-title">Services</h2>' in page
    assert page.index("Hot meals") < page.index("Legal clinic")  # by need, then name
    assert page.count("Listed by the nonprofit, not checked by Better Volunteer.") == 2
    assert "Anyone who lives in the county." in page and "English, Spanish" in page
    assert "gethelp.css" in page and "Look for other help near you" not in page


def test_the_page_links_to_the_search_while_the_search_is_on(client, all_on, org):
    make_service(org)
    page = page_of(client, org).content.decode()
    assert f'href="{reverse("gethelp:search")}">Look for other help near you</a>' in page


def test_a_hidden_service_is_not_shown(client, help_switch, org):
    help_switch(services_enabled=True)
    make_service(org, name="Hidden by staff", hidden=True)
    make_service(org, name="Shown")
    page = page_of(client, org).content.decode()
    assert "Shown" in page and "Hidden by staff" not in page


def test_a_page_that_waits_for_approval_shows_no_services_even_to_its_team(
    client, help_switch, org, owner
):
    help_switch(services_enabled=True)
    make_service(org)
    org.status = "pending"
    org.save()
    client.force_login(owner)
    response = page_of(client, org)
    assert response.status_code == 200 and b"Only your team can see this page" in response.content
    assert b"help-title" not in response.content


def test_a_business_page_never_shows_services(client, help_switch, other_org):
    help_switch(services_enabled=True)
    make_service(other_org)  # a business can hold a row only by hand
    page = page_of(client, other_org).content.decode()
    assert "help-title" not in page and "gethelp.css" not in page


def test_the_dashboard_links_the_team_to_its_services_with_the_count(
    client, help_switch, org, owner
):
    client.force_login(owner)
    assert "/manage/help/" not in dashboard_of(client, org)  # off
    help_switch(services_enabled=True)
    page = dashboard_of(client, org)
    assert "List your services" in page and f"/o/{org.slug}/manage/help/" in page
    make_service(org)
    make_service(org, name="Second service")
    assert "Services you list: 2" in dashboard_of(client, org)


def test_a_business_dashboard_has_no_services_link(client, help_switch, other_org, stranger):
    help_switch(services_enabled=True)
    client.force_login(stranger)  # Stan owns the business
    assert "/manage/help/" not in dashboard_of(client, other_org)
