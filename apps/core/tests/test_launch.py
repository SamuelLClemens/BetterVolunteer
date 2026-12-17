"""Launch gates (L3): no tab opens an empty page. A visitor sees Calendar once their market has its own observances (package D) and Explore once it has five upcoming days, Perks once one business has pledged, Donate only when money works; members keep their own menus; the market is the chosen country, else the United States."""

import re
from dataclasses import replace
from datetime import timedelta

import pytest
from django.db import OperationalError, connection
from django.test import RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core import launch
from apps.core.context import shell
from apps.events.tests.conftest import make_day
from apps.rewards.models import Pledge

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fresh_gates(monkeypatch):
    """What one test reads must not be kept for the next; the jobs switch stands ON, as shipped (its own tests: apps/jobs/tests/test_nav.py)."""
    monkeypatch.setattr(launch.Gates, "jobs", True)
    launch._kept.clear()
    yield
    launch._kept.clear()


def labels(entries):
    return [str(entry["label"]) for entry in entries]


def menus(client, path="/en/"):
    """What a visitor's wide header and phone bar list on this page."""
    context = client.get(path).context
    return labels(context["nav_top"]), labels(context["nav_bar"])


def days(org, count, **fields):
    for n in range(count):
        make_day(org, title=f"Day {n}", **fields)


def test_an_empty_market_offers_a_visitor_only_pages_that_have_something(client):
    top, bar = menus(client)
    assert top == ["Calendar", "Jobs", "For nonprofits", "For businesses", "Log in"]
    assert (
        bar
        == [
            "Home",
            "For nonprofits",
            "For businesses",
        ]
    )  # BV-UI4: Log in is the top bar's phone button, not a tab; the audience pages fill the bar; Jobs, and Calendar until Explore opens, are header only


def test_explore_and_calendar_appear_once_a_market_has_five_upcoming_days(client, org):
    days(org, 4)
    assert "Explore" not in menus(client)[0]
    days(org, 1)
    top, bar = menus(client)
    assert top[:2] == ["Explore", "Calendar"]
    assert bar == ["Home", "Explore", "Calendar"]


def test_only_open_upcoming_days_of_approved_nonprofits_count(client, org, pending_org):
    gone = timezone.now() - timedelta(days=2)
    days(org, 5, status="cancelled")
    days(org, 5, starts_at=gone, ends_at=gone + timedelta(hours=3))
    days(pending_org, 5)
    assert "Explore" not in menus(client)[0]


def test_a_market_counts_only_its_own_days_and_the_default_is_the_united_states(client, org):
    days(org, 5, country="IL")
    assert "Explore" not in menus(client)[0]
    client.cookies["bv_market"] = "IL"
    assert menus(client)[0][:2] == ["Explore", "Calendar"]
    client.cookies["bv_market"] = "nonsense"  # not a market: back to the default
    assert "Explore" not in menus(client)[0]


def test_perks_appears_once_a_business_in_the_market_has_pledged(client, pledged):
    assert menus(client)[0][:2] == [
        "Calendar",
        "Perks",
    ]  # Calendar opens on observances (package D)
    pledged.country = "IL"
    pledged.save()
    assert "Perks" not in menus(client)[0]
    pledged.country = "US"
    pledged.save()
    Pledge.objects.filter(org=pledged).update(ended_at=timezone.now())
    assert "Perks" not in menus(client)[0]


def test_a_gate_that_cannot_be_read_stays_closed_and_the_page_still_renders(client, monkeypatch):
    def broken(country):
        raise OperationalError("synthetic: the database is away")

    monkeypatch.setattr(launch.events, "upcoming_count", broken)
    response = client.get("/en/")
    assert response.status_code == 200
    assert "Explore" not in labels(response.context["nav_top"])


@override_settings(LAUNCH_GATE_SECONDS=60)
def test_the_counts_are_kept_for_a_while_so_a_visit_does_not_read_them_again(client, org):
    launch._kept.clear()
    try:
        menus(client)  # reads the counts
        days(org, 5)
        with CaptureQueriesContext(connection) as queries:
            top, _bar = menus(client)
        assert "Explore" not in top  # still the count of a moment ago
        assert not [q for q in queries if "events_event" in q["sql"]]
    finally:
        launch._kept.clear()
    assert menus(client)[0][:2] == ["Explore", "Calendar"]


def test_donate_is_hidden_from_visitors_until_money_works(client, monkeypatch):
    top, bar = menus(client)
    assert "Donate" not in top and "Donate" not in bar
    real = launch.numbers()
    monkeypatch.setattr(launch, "numbers", lambda: replace(real, money_donations_open=True))
    top, bar = menus(client)
    assert "Donate" in top and "Donate" in bar


def test_a_member_keeps_the_member_menus_and_donate_benefits(client, volunteer):
    client.force_login(volunteer)
    context = client.get("/en/find/").context
    assert labels(context["nav_bar"]) == ["Home", "Explore", "Calendar", "Rewards", "Profile"]
    assert "Donate" not in labels(context["nav_top"])
    assert "Donate benefits" in labels(context["account_menu"])


def test_a_members_page_reads_no_launch_count(volunteer):
    request = RequestFactory().get("/en/")
    request.user = volunteer
    with CaptureQueriesContext(connection) as queries:
        shell(request)
    assert not [q for q in queries if "events_event" in q["sql"] or "rewards_pledge" in q["sql"]]


def test_the_landing_page_sends_volunteers_to_the_waiting_list_until_days_open(client, org):
    html = client.get("/en/").content.decode()
    assert 'class="door for-volunteers" href="/en/waitlist/?as=member"' in html
    assert "Tell me when days open near me" in html
    days(org, 5)
    html = client.get("/en/").content.decode()
    assert 'class="door for-volunteers" href="/en/opportunities/"' in html
    assert "Find a volunteer day near you" in html


def test_request_an_invitation_replaces_join_while_sign_up_is_by_invitation(client):
    html = client.get("/en/").content.decode()
    header = html.split("</header>")[0]
    assert 'href="/en/waitlist/">Request an invitation</a>' in header
    # "Join the revolution" heads the last block (owner, 2026-12-17); the words under it say that it is by invitation.
    last = html.split("Join the revolution</h2>")[1].split("</section>")[0]
    assert "by invitation in the United States" in last and "Request an invitation" in last
    assert ">Join<" not in html
    with override_settings(INVITE_ONLY=False):
        html = client.get("/en/").content.decode()
    assert "Request an invitation" not in html and ">Join<" in html.split("</header>")[0]


def footer(client, path="/en/privacy/"):
    return client.get(path).content.decode().split('<footer class="footer">')[1]


def test_the_footer_lists_volunteer_opportunities_only_where_it_opens_days(client, org):
    assert "Volunteer opportunities" not in footer(client)
    days(org, 5)
    assert "Volunteer opportunities" in footer(client)


def test_a_member_always_has_volunteer_opportunities_in_the_footer(client, volunteer):
    client.force_login(volunteer)
    assert "Volunteer opportunities" in footer(client)


def test_audience_pages_ask_for_an_invitation_while_sign_up_is_by_invitation(client, volunteer):
    html = client.get("/en/nonprofits/").content.decode()
    assert 'href="/en/waitlist/?as=nonprofit"' in html and "Register your nonprofit" not in html
    client.force_login(volunteer)
    assert 'href="/en/o/new/?kind=business"' in client.get("/en/businesses/").content.decode()


@override_settings(INVITE_ONLY=False)
def test_audience_pages_register_an_organisation_once_sign_up_is_open(client):
    html = client.get("/en/nonprofits/").content.decode()
    assert 'href="/en/o/new/?kind=nonprofit"' in html and "Request an invitation" not in html


@pytest.mark.parametrize(("code", "brand"), [("en", "Better Volunteer"), ("he", "עדיף להתנדב")])
def test_the_join_page_names_the_brand_once_in_its_title(client, code, brand):
    title = re.search(r"<title>(.*?)</title>", client.get(f"/{code}/join/").content.decode(), re.S)
    assert title[1].count(brand) == 1


LATIN_SENTENCE = re.compile(r"(?:[A-Za-z][A-Za-z'’-]*\s+){2}[A-Za-z][A-Za-z'’-]*")


@pytest.mark.parametrize(
    "path",
    [
        "/he/",
        "/he/nonprofits/",
        "/he/businesses/",
        "/he/levels/",
        "/he/plans/",
        "/he/about/",
        "/he/privacy/",
        "/he/waitlist/",
        "/he/login/",
        "/he/join/",
    ],
)
def test_the_hebrew_front_door_has_no_english_sentence_left(client, path):
    html = client.get(path).content.decode().split("<body", 1)[1]
    html = re.sub(r"<(script|svg|details|select)\b.*?</\1>", " ", html, flags=re.S)
    html = re.sub(r"<a [^>]*hreflang=.*?</a>", " ", html, flags=re.S)  # the languages' own names
    # a <select> is skipped for the same reason: the waiting list's language choice names each language in itself
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert LATIN_SENTENCE.findall(text) == []
