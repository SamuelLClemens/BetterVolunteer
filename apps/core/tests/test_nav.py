"""Navigation tests: each context shows only pages that exist, organisation pages carry the organisation, and the bar needs two items."""

from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory

from apps.core import launch
from apps.core.context import shell

FUTURE = "apps.core.tests.future_urls"  # stand-ins for pages that later slices build
BARE = "apps.core.tests.bare_urls"  # only the landing and audience pages


@pytest.fixture
def open_gates(monkeypatch):
    """Every launch gate open, as once a market has days, a pledged business, money donations and the jobs switch (closed gates: test_launch.py)."""
    for name in ("days", "pledges", "money", "jobs"):
        monkeypatch.setattr(launch.Gates, name, True)


def nav(path, user=None, org=None):
    request = RequestFactory().get(path)
    request.user = user or AnonymousUser()
    if org is not None:
        request.org = org
    context = shell(request)
    bar = [str(entry["label"]) for entry in context["nav_bar"]]
    top = [str(entry["label"]) for entry in context["nav_top"]]
    return bar, top, context


def test_visitors_see_only_the_pages_that_exist_today(open_gates):
    bar, top, _context = nav("/en/")
    assert bar == ["Home", "Explore", "Calendar", "Donate", "Log in"]  # the calendar is built in C4
    assert top == [
        "Explore",
        "Calendar",
        "Perks",
        "Jobs",
        "For nonprofits",
        "For businesses",
        "Donate",
        "Log in",
    ]  # Perks (G3), Jobs (J2: header only, so the bar is as before)


@pytest.mark.urls(BARE)
def test_the_bar_is_hidden_until_it_has_two_items(open_gates):
    bar, top, context = nav("/en/")
    assert bar == []  # Home alone is not navigation
    assert top == ["For nonprofits", "For businesses"]
    assert context["nav_bar"] == []


@pytest.mark.django_db
def test_members_today_get_home_and_explore_and_an_account_menu(django_user_model, open_gates):
    member = django_user_model(email="member@example.com")
    bar, top, context = nav("/en/home/", user=member)
    assert bar == [
        "Home",
        "Explore",
        "Calendar",
        "Rewards",
        "Profile",
    ]  # Rewards (D2), Profile (C10)
    assert [item["label"] for item in context["account_menu"]] == [
        "Notices",
        "Inbox",
        "Hours",
        "Reviews",
        "Member card",
        "Quests",
        "Perks near me",
        "Jobs",
        "Donate benefits",
        "People",
        "Connections",
        "Settings",
    ]  # E4, M2, C6, C8, C9, GM1, G3, J2, G6, C12, PV1b


@pytest.mark.urls(FUTURE)
def test_items_appear_once_their_slice_builds_the_page(open_gates):
    bar, top, _context = nav("/en/")
    assert bar == ["Home", "Explore", "Calendar", "Log in"]
    assert top == ["Explore", "Calendar", "For nonprofits", "For businesses", "Log in"]


@pytest.mark.urls(FUTURE)
def test_members_get_the_member_navigation(django_user_model):
    member = django_user_model(email="member@example.com")
    bar, top, context = nav("/en/home/", user=member)
    assert bar == ["Home", "Explore", "Calendar"]
    assert "For nonprofits" not in top
    assert [entry["url"] for entry in context["nav_bar"] if entry["current"]] == ["/en/home/"]


@pytest.mark.urls(FUTURE)
def test_organisation_pages_use_their_kind_and_slug():
    cafe = SimpleNamespace(kind="business", slug="corner-cafe")
    bar, _top, context = nav("/en/o/corner-cafe/manage/team/", org=cafe)
    assert bar == ["Dashboard", "Team", "Profile"]
    urls = {str(entry["label"]): entry["url"] for entry in context["nav_bar"]}
    assert urls["Dashboard"] == "/en/o/corner-cafe/manage/"
    current = [str(entry["label"]) for entry in context["nav_bar"] if entry["current"]]
    assert current == ["Team"]  # the longest matching section wins over the dashboard


@pytest.mark.urls(FUTURE)
def test_nonprofits_get_their_own_navigation():
    shelter = SimpleNamespace(kind="nonprofit", slug="city-shelter")
    bar, _top, _context = nav("/en/o/city-shelter/manage/", org=shelter)
    assert bar == ["Dashboard", "Profile"]


@pytest.mark.urls(FUTURE)
def test_join_button_returns_visitors_to_this_page_and_register_appears_with_organisations(
    client, open_gates
):
    html = client.get("/en/nonprofits/").content.decode()
    assert 'href="/en/join/?next=%2Fen%2Fnonprofits%2F"' in html
    assert 'href="/en/o/new/?kind=nonprofit"' in html
