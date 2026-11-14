"""FD1: the tabs, the old addresses that redirect (301, query kept), the zero-results next steps, Israel (kilometres, Hebrew city names, a Friday and Saturday weekend) and the one-country rule (M1, and CS1's instance mode)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone, translation

from apps.jobs import config as jobs_config
from apps.nearme import config

from .fd1 import SAN_MARCOS, TEL_AVIV, at, counts, day, titles
from .test_kinds import pledge, shop

pytestmark = pytest.mark.django_db
Z = "America/Chicago"
JERUSALEM = "Asia/Jerusalem"


def get(client, market="US", name="nearme:find", **query):
    client.cookies["bv_market"] = market
    return client.get(reverse(name), query)


@pytest.fixture
def two_countries(cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    day(
        cities["telaviv"],
        "Tel Aviv kitchen",
        ["food"],
        country="IL",
        city="Tel Aviv",
        timezone=JERUSALEM,
        pin=TEL_AVIV,
        starts_at=at(JERUSALEM, 5, 10),
    )
    day(
        cities["telaviv"],
        "Tel Aviv Sunday",
        ["food"],
        country="IL",
        city="Tel Aviv",
        timezone=JERUSALEM,
        pin=TEL_AVIV,
        starts_at=at(JERUSALEM, 7, 10),
    )
    day(cities["haifa"], "חיפה", ["animals"], country="IL", city="חיפה", timezone=JERUSALEM, pin=(Decimal("32.794000"), Decimal("34.989600")), starts_at=at(JERUSALEM, 3, 18))  # fmt: skip


def test_the_old_calendar_address_redirects_with_the_query_kept(client):
    got = client.get(
        reverse("events:calendar"),
        {"month": "2026-12", "day": "2026-12-03", "cause": "food", "mine": "1"},
    )
    assert got.status_code == 301
    target = got["Location"]
    assert (
        target.startswith(reverse("nearme:find"))
        and "view=month" in target
        and "tab=opportunities" in target
    )
    for kept in ("month=2026-12", "day=2026-12-03", "cause=food", "mine=1"):
        assert kept in target
    listed = client.get(
        reverse("events:calendar"), {"view": "list", "near": "78701", "within": "10"}
    )
    assert (
        listed.status_code == 301
        and "view=" not in listed["Location"]
        and "near=78701" in listed["Location"]
    )
    assert client.get(listed["Location"]).status_code == 200  # the target opens


@pytest.mark.parametrize(
    ("old", "tab"),
    [({}, "nonprofits"), ({"what": "days"}, "opportunities"), ({"what": "perks"}, "perks")],
)
def test_the_old_near_me_address_redirects_with_the_query_kept(client, on, old, tab):
    got = client.get(
        reverse("nearme:search"), {**old, "cause": "food", "place": "78701", "radius": "50"}
    )
    assert got.status_code == 301
    for kept in (f"tab={tab}", "cause=food", "near=78701", "within=50"):
        assert kept in got["Location"]
    assert "place=" not in got["Location"] and "what=" not in got["Location"]


def test_near_me_stays_a_404_while_its_switch_is_off(client, monkeypatch):
    monkeypatch.setattr(config, "settings", lambda: config.Settings(enabled=False))
    assert client.get(reverse("nearme:search")).status_code == 404
    assert "nonprofits" not in {key for key, *_ in get(client).context["tab_links"]}


def test_perks_appears_as_a_tab_only_once_a_business_pledged(client, two_countries):
    assert "perks" not in {key for key, *_ in get(client).context["tab_links"]}


def test_the_nonprofits_and_perks_tabs_follow_the_filters_and_the_market(
    client, two_countries, cities, django_user_model
):
    page = get(client, tab="nonprofits", cause="food", near="Austin", within="25")
    assert [card.org.name for card in page.context["result"].cards] == ["Austin Pantry"]
    assert (
        any(c[0] == "food" for c in page.context["cause_facet"])
        and "Tel Aviv Kitchen" not in page.content.decode()
    )
    pledge(
        shop(django_user_model, "Corner Cafe", "Austin"), Decimal("30.2672"), Decimal("-97.7431")
    )
    pledge(shop(django_user_model, "Cafe Il", "Tel Aviv", "IL"), TEL_AVIV[0], TEL_AVIV[1])
    perks = get(client, tab="perks", near="Austin")
    html = perks.content.decode()
    assert "Corner Cafe" in html and "Cafe Il" not in html
    assert "perks" in {key for key, *_ in perks.context["tab_links"]}
    israeli = get(client, "IL", tab="perks").content.decode()
    assert "Cafe Il" in israeli and "Corner Cafe" not in israeli


def test_jobs_appears_as_a_tab_only_while_its_switch_is_on(client, two_countries, monkeypatch):
    monkeypatch.setattr(jobs_config, "enabled", lambda: False)
    assert "jobs" not in {key for key, *_ in get(client).context["tab_links"]}
    monkeypatch.setattr(jobs_config, "enabled", lambda: True)
    tabs = {key: url for key, _label, url, _cur in get(client, cause="food").context["tab_links"]}
    assert tabs["jobs"].startswith(reverse("jobs:list")) and "cause=food" in tabs["jobs"]


def test_zero_results_always_offer_a_next_step(client, two_countries):
    page = get(client, near="Dallas", within="5", cause="animals")
    assert titles(page) == []
    rescue = page.context["rescue"]
    assert rescue.nearest and rescue.remove  # the nearest options, and every filter can be removed
    assert rescue.nearest[0].event.title == "Austin pantry"
    html = page.content.decode()
    assert "Tell me when one appears" in html and "Remove the filter" in html
    assert "Tell us when more opens" in html


def test_zero_results_offer_a_wider_radius_that_has_results(client, two_countries, cities):
    day(
        cities["marcos"],
        "Marcos clinic",
        ["health"],
        pin=SAN_MARCOS,
        city="San Marcos, TX",
        starts_at=at(Z, 6, 9),
    )
    page = get(client, near="Austin", within="5", cause="health")
    assert titles(page) == []
    assert [(radius, count) for radius, count, _url in page.context["rescue"].wider] == [(50, 1)]
    html = page.content.decode()
    assert "Widen to 50 mi: 1 opportunity" in html and "within=50" in html
    assert titles(get(client, near="Austin", within="50", cause="health")) == ["Marcos clinic"]


def test_zero_results_offer_online_roles(client, two_countries, cities):
    day(
        cities["austin"],
        "Web help",
        ["education"],
        remote=True,
        venue_name="Online",
        city="",
        pin=(0, 0),
        starts_at=at(Z, 4, 19),
    )
    page = get(client, near="Dallas", within="5", cause="education")
    assert titles(page) == [] and page.context["rescue"].online == 1
    assert "See 1 online role" in page.content.decode()
    assert client.get("/en/find/" + page.context["rescue"].online_address).status_code == 200


def test_israel_uses_kilometres_hebrew_cities_and_a_friday_saturday_weekend(client, two_countries):
    page = get(client, "IL")
    assert page.context["find"].unit == "km" and "25 km" in page.content.decode()
    assert set(titles(page)) == {"Tel Aviv kitchen", "Tel Aviv Sunday", "חיפה"}
    assert counts(page, "dow") == {
        "weekday": 2,
        "weekend": 1,
        "rest": 3,
    }  # Friday counts, Sunday does not; none is in Shabbat (CS4)
    assert titles(get(client, "IL", dow="weekend")) == ["Tel Aviv kitchen"]
    hebrew = get(client, "IL", near="חיפה", within="10")
    assert titles(hebrew) == ["חיפה"] and "km" in hebrew.context["page"].cards[0].away
    # Both stand at the same distance, so the order follows their dates; `at()` picks the next Friday and the next
    # Sunday, and on a Saturday or Sunday the Sunday comes first. Sorted, the test no longer depends on the weekday.
    assert sorted(titles(get(client, "IL", near="Tel Aviv", within="10"))) == [
        "Tel Aviv Sunday",
        "Tel Aviv kitchen",
    ]
    with translation.override("he"):
        assert get(client, "IL").status_code == 200


OTHERS = {
    "US": ("Tel Aviv kitchen", "Tel Aviv Sunday", "Tel Aviv Kitchen", "Cafe Il"),
    "IL": ("Austin pantry", "Austin Pantry", "Corner Cafe"),
}


@pytest.mark.parametrize("market", ["US", "IL"])
def test_each_market_never_shows_the_other_country_on_any_tab(
    client, two_countries, market, django_user_model
):
    pledge(
        shop(django_user_model, "Corner Cafe", "Austin"), Decimal("30.2672"), Decimal("-97.7431")
    )
    pledge(shop(django_user_model, "Cafe Il", "Tel Aviv", "IL"), TEL_AVIV[0], TEL_AVIV[1])
    seen = ""
    for tab in ("opportunities", "nonprofits", "perks"):
        for query in (
            {},
            {"near": "Austin"},
            {"near": "Tel Aviv"},
            {"cause": "food"},
            {"view": "month"},
        ):
            html = get(client, market, tab=tab, **query).content.decode()
            seen += html
            for word in OTHERS[market]:
                assert word not in html, (tab, query, word)
    own = "Austin pantry" if market == "US" else "Tel Aviv kitchen"
    assert own in seen  # so the pass is not an empty page


@pytest.mark.parametrize(("country", "other"), [("US", "Tel Aviv"), ("IL", "Austin pantry")])
def test_an_instance_shows_its_own_country_whatever_the_cookie_says(
    client, two_countries, settings, country, other
):
    settings.BV_COUNTRY = country
    for cookie in ("US", "IL"):
        page = get(client, cookie)
        assert other not in page.content.decode() and len(titles(page)) >= 1
        assert get(client, cookie, country="US" if country == "IL" else "IL").status_code == 404


def test_a_past_cancelled_or_unapproved_day_is_never_listed(client, cities, on, owner):
    day(
        cities["austin"],
        "Past",
        ["food"],
        starts_at=timezone.now() - timedelta(days=3),
        ends_at=timezone.now() - timedelta(days=2),
    )
    day(cities["austin"], "Cancelled", ["food"], starts_at=at(Z, 6, 10), status="cancelled")
    from .conftest import make_org

    waiting = make_org(owner, "Waiting Org", "Austin", status="pending")
    day(waiting, "Unapproved", ["food"], starts_at=at(Z, 6, 10))
    assert titles(get(client)) == []
