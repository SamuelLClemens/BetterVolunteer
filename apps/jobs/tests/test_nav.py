"""The Jobs menu item (J2): visitors' header and phone bar, members' account menu, none while the switch is off, and a page that opens."""

import pytest

from apps.core import launch

pytestmark = pytest.mark.django_db


def labels(entries):
    return [str(entry["label"]) for entry in entries]


def menus(client, path="/en/"):
    """What a visitor's wide header and phone bar list on this page."""
    context = client.get(path).context
    return labels(context["nav_top"]), labels(context["nav_bar"])


def test_a_visitor_sees_jobs_in_the_wide_header_and_never_as_a_phone_tab(on, client, monkeypatch):
    """A fifth phone tab clips "Nonprofits" and "Businesses" at 375 px (81 and 86 px needed, 75 there), so Jobs is header only."""
    # An empty market has no upcoming days, so Explore and Calendar are hidden.
    top, bar = menus(client)
    assert "Explore" not in top and "Jobs" in top and "Jobs" not in bar
    assert bar == ["Home", "For nonprofits", "For businesses", "Log in"]  # as before J2
    monkeypatch.setattr(launch.Gates, "days", True)
    top, bar = menus(client)
    assert "Explore" in top and "Jobs" in top and "Jobs" not in bar


def test_a_visitor_sees_no_jobs_item_while_the_switch_is_off(off, client):
    top, bar = menus(client)
    assert "Jobs" not in top and "Jobs" not in bar


def test_a_member_finds_jobs_in_the_account_menu(on, users, client):
    client.force_login(users["viewer"])
    entries = client.get("/en/find/").context["account_menu"]
    assert [entry["url"] for entry in entries if str(entry["label"]) == "Jobs"] == ["/en/jobs/"]


def test_a_member_sees_no_jobs_entry_while_the_switch_is_off(off, users, client):
    client.force_login(users["viewer"])
    assert "Jobs" not in labels(client.get("/en/find/").context["account_menu"])


def test_the_menu_link_opens_the_page_even_with_no_openings(on, client):
    page = client.get("/en/jobs/")
    assert page.status_code == 200
    assert "No job openings match yet" in page.content.decode()
