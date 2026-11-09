"""Market defaults (L5a): a visitor's market sets the default country of Explore, Calendar, Perks, nonprofit search, registration and Log hours; an explicit `?country=` and a member's own days always win (docs/LAUNCH.md D1)."""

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


def test_the_calendar_lists_the_markets_days_in_both_views(client, both_markets):
    month = timezone.localdate(timezone.now() + timedelta(days=3)).strftime("%Y-%m")
    url = reverse("events:calendar") + f"?view=list&month={month}"
    first = client.get(url).context["dates"]
    assert [d.title for _date, days in first for d in days] == ["Austin pantry"]
    as_market(client, "IL")
    assert [d.title for _date, days in client.get(url).context["dates"] for d in days] == [
        "Haifa beach"
    ]


def test_a_members_own_days_are_not_narrowed_to_the_market(client, org, volunteer):
    day = make_day(org, title="Haifa beach", country="IL")
    services.join(volunteer, day)
    client.force_login(volunteer)
    month = timezone.localdate(day.starts_at).strftime("%Y-%m")
    url = reverse("events:calendar") + f"?view=list&month={month}&mine=1"
    assert [d.title for _date, days in client.get(url).context["dates"] for d in days] == [
        "Haifa beach"
    ]  # the market is the United States, the member's day is in Israel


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


def test_nonprofit_search_opens_on_the_market_and_an_explicit_country_wins(client, monkeypatch):
    # a register is loaded for each country (none is in the test database)
    registers = [SimpleNamespace(country="IL"), SimpleNamespace(country="US")]
    monkeypatch.setattr(listed.listing, "countries", lambda: registers)
    url = reverse("orgs:find")
    assert client.get(url).context["country"] == "US"
    as_market(client, "IL")
    assert client.get(url).context["country"] == "IL"
    assert client.get(url + "?country=US").context["country"] == "US"
    assert client.get(url + "?country=XX").context["country"] == "IL"  # an unknown one falls back


def test_registration_opens_on_the_market_and_an_explicit_country_wins(client, volunteer):
    client.force_login(volunteer)
    url = reverse("orgs:new") + "?kind=nonprofit"
    assert client.get(url).context["form"]["country"].value() == "US"
    as_market(client, "IL")
    assert client.get(url).context["form"]["country"].value() == "IL"
    assert client.get(url + "&country=US").context["form"]["country"].value() == "US"
    assert client.get(url + "&country=other").context["form"]["country"].value() == "other"


def test_log_hours_puts_register_entries_of_the_visitors_country_first(monkeypatch, volunteer):
    entries = [
        SimpleNamespace(country=code, name=name)
        for code, name in (
            ("IL", "Amuta one"),
            ("US", "Charity one"),
            ("IL", "Amuta two"),
            ("US", "Charity two"),
        )
    ]
    monkeypatch.setattr(find.listing, "find_all", lambda text: ([], entries, False, False))
    first = find.look(volunteer, "charity", "US")["entries"]
    assert [e.name for e in first] == ["Charity one", "Charity two", "Amuta one", "Amuta two"]
    second = find.look(volunteer, "charity", "IL")["entries"]
    assert [e.name for e in second] == ["Amuta one", "Amuta two", "Charity one", "Charity two"]
    assert [e.name for e in find.look(volunteer, "charity")["entries"]][
        0
    ] == "Amuta one"  # no country: unchanged order
