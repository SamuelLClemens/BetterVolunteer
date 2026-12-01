"""Market defaults (L5a): a visitor's market sets the default country of Explore, Calendar, Perks, nonprofit search, registration and Log hours; an explicit `?country=` wins; a member's own days follow the market too (package D, the two sites share nothing)."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import services
from apps.events.tests.conftest import make_day
from apps.hours import find
from apps.orgs import listed

pytestmark = pytest.mark.django_db


def titles(days):
    return sorted(day.title for day in days)


def as_market(client, code):
    client.cookies["bv_market"] = code


@pytest.fixture
def both_markets(org):
    make_day(org, title="Austin pantry", country="US", city="Austin")
    make_day(org, title="Haifa beach", country="IL", city="Haifa")


def test_explore_lists_the_days_of_the_visitors_market(client, both_markets):
    url = reverse("events:list")
    assert titles(client.get(url).context["search"].days) == [
        "Austin pantry"
    ]  # nothing chosen: the United States
    as_market(client, "IL")
    assert titles(client.get(url).context["search"].days) == ["Haifa beach"]
    page = client.get(url).context["search"]
    assert page.known == 1  # "known" counts the market's days, so the empty state tells the truth


def test_the_find_page_lists_the_markets_days_in_both_views(client, both_markets):
    month = timezone.localdate(timezone.now() + timedelta(days=3)).strftime("%Y-%m")
    url = reverse("nearme:find")
    first = client.get(url).context["page"].cards
    assert [card.event.title for card in first] == ["Austin pantry"]
    as_market(client, "IL")
    assert [card.event.title for card in client.get(url).context["page"].cards] == ["Haifa beach"]
    grid = client.get(url, {"view": "month", "month": month}).context
    assert grid["month_count"] == 1  # the month view holds the market's day too


def test_a_members_own_days_follow_the_market(client, org, volunteer):
    """Package D: the two sites share nothing, so "Mine" on the US site never shows an Israeli day (this replaced docs/LAUNCH.md D1's "own days always win")."""
    haifa = make_day(org, title="Haifa beach", country="IL")
    austin = make_day(org, title="Austin pantry", country="US", starts_at=haifa.starts_at)
    services.join(volunteer, haifa)
    services.join(volunteer, austin)
    client.force_login(volunteer)
    month = timezone.localdate(haifa.starts_at).strftime("%Y-%m")
    url = reverse("nearme:find") + f"?view=month&month={month}&mine=1"
    context = client.get(url).context
    assert context["only_mine"] and context["month_count"] == 1  # the US day only
    titles_shown = [t for row in context["weeks"] for cell in row for t in cell.titles]
    assert titles_shown == ["Austin pantry"]
    as_market(client, "IL")
    titles_shown = [
        t for row in client.get(url).context["weeks"] for cell in row for t in cell.titles
    ]
    assert titles_shown == ["Haifa beach"]


def test_a_day_opens_in_any_market(client, org):
    day = make_day(org, title="Haifa beach", country="IL")
    assert client.get(reverse("events:detail", args=[day.pk])).status_code == 200


def test_perks_lists_the_businesses_of_the_visitors_market(client, pledged):
    url = reverse("rewards:perks")
    pledged.country = "US"
    pledged.save()
    assert client.get(url).context["found"].total == 1
    as_market(client, "IL")
    found = client.get(url).context["found"]
    assert found.total == 0 and found.known is False  # nobody has pledged in Israel yet
    pledged.country = "IL"
    pledged.save()
    assert client.get(url).context["found"].total == 1


def test_nonprofit_search_follows_the_market_and_ignores_a_country_in_the_address(
    client, monkeypatch
):
    # a register is loaded for each country (none is in the test database)
    registers = [SimpleNamespace(country="IL"), SimpleNamespace(country="US")]
    monkeypatch.setattr(listed.listing, "countries", lambda: registers)
    url = reverse("orgs:find")
    assert client.get(url).context["country"] == "US"
    as_market(client, "IL")
    assert client.get(url).context["country"] == "IL"
    assert client.get(url + "?country=US").context["country"] == "IL"  # M1: no second country
    assert client.get(url + "?country=XX").context["country"] == "IL"


def test_registration_opens_on_the_market_and_an_explicit_country_wins(client, volunteer):
    client.force_login(volunteer)
    url = reverse("orgs:new") + "?kind=nonprofit"
    assert client.get(url).context["form"]["country"].value() == "US"
    as_market(client, "IL")
    assert client.get(url).context["form"]["country"].value() == "IL"
    assert client.get(url + "&country=US").context["form"]["country"].value() == "US"
    assert client.get(url + "&country=other").context["form"]["country"].value() == "other"


def test_log_hours_searches_the_visitors_country_only(monkeypatch, volunteer):
    asked = []

    def fake(text, country):
        asked.append(country)
        return [], [SimpleNamespace(country=country, name="Entry")], False, False

    monkeypatch.setattr(find.listing, "find_all", fake)
    for market in ("US", "IL"):
        entries = find.look(volunteer, "charity", market)["entries"]
        assert [e.country for e in entries] == [market]
    assert asked == ["US", "IL"]  # the other country's register is never asked (M1)
