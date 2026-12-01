"""Browse page tests (L7): a country's states or letters, a region's cities, a city's organizations 50 to a page; the counts, three taps to any organization, noindex, the market, and the 404s."""

import re
from urllib.parse import urlencode

import pytest

from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import browse as register

from .conftest import _entry, url

ACTIVE, INACTIVE, CHARITY = (
    RegistryStatus.ACTIVE,
    RegistryStatus.INACTIVE,
    RegistryKind.PUBLIC_CHARITY,
)
ASSOCIATION, ENDOWMENT = RegistryKind.ASSOCIATION, RegistryKind.ENDOWMENT


def us(number, name, city, status=ACTIVE):
    return _entry("US", f"99{number:07d}", name, city, status, CHARITY)


@pytest.fixture
def browse_registry(db):
    """Synthetic entries: Texas has Austin (3) and Dallas (2, one not active); Illinois one; one US entry gives no state; Israel has Haifa (2), Tel Aviv (1) and an endowment with no city."""
    RegistryEntry.objects.bulk_create(
        [
            us(1, "Example Food Bank Inc", "Austin, TX"),
            us(2, "Example Animal Rescue", "Austin, TX"),
            us(3, "Example Youth League", "Austin, TX"),
            us(4, "Example Library Friends", "Dallas, TX"),
            us(5, "Example Closed Club", "Dallas, TX", INACTIVE),
            us(6, "Example Garden Club", "Springfield, IL"),
            us(7, "Example Stateless Group", "Nowhere"),
            _entry("IL", "589990019", 'עמותת דוגמה (ע"ר)', "חיפה", ACTIVE, ASSOCIATION, "Example Association"),
            _entry("IL", "589990027", "עמותה שנייה", "חיפה", ACTIVE, ASSOCIATION),
            _entry("IL", "589990035", "עמותת תל אביב", "תל אביב", ACTIVE, ASSOCIATION),
            _entry("IL", "599990017", "הקדש לדוגמה", "", ACTIVE, ENDOWMENT),
        ]
    )  # fmt: skip


def browse(country="US", **query):
    base = url("browse", country=country)
    return f"{base}?{urlencode(query)}" if query else base


def link(html, text):
    """The address of the first link whose visible text starts with `text`."""
    found = re.search(rf'href="([^"]+)"[^>]*>(?:<span>|<bdi>)?{re.escape(text)}', html)
    assert found, f"no link to {text!r}"
    return found.group(1).replace("&amp;", "&")


# --- The three levels, with their counts ---------------------------------------------------------


def test_the_first_level_lists_the_states_with_their_counts(client, browse_registry):
    response = client.get(browse())
    html = response.content.decode()
    assert response.status_code == 200
    assert response.context["total"] == 6  # the inactive entry is not listed
    counts = {place["label"]: place["count"] for place in response.context["places"]}
    assert counts == {"Illinois": 1, "Texas": 4, "Not given": 1}
    assert sum(counts.values()) == RegistryEntry.objects.filter(country="US", status=ACTIVE).count()
    assert "Texas" in html and "IRS Publication 78" in html


def test_a_state_lists_its_cities_with_their_counts(client, browse_registry):
    response = client.get(browse(region="TX"))
    assert response.status_code == 200
    groups = response.context["groups"]
    cities = {p["label"]: p["count"] for group in groups for p in group["places"]}
    assert cities == {"Austin": 3, "Dallas": 1}
    assert response.context["jump"] is False and response.context["count"] == 4


def test_a_city_lists_its_organizations_in_name_order(client, browse_registry):
    response = client.get(browse(region="TX", city="Austin, TX"))
    names = [entry.name for entry in response.context["entries"]]
    assert names == ["Example Animal Rescue", "Example Food Bank Inc", "Example Youth League"]
    assert "Showing 1 to 3 of 3" in response.content.decode()
    assert url("listed", country="US", number="990000002") in response.content.decode()


def test_a_not_active_entry_is_not_listed_or_counted(client, browse_registry):
    html = client.get(browse(region="TX", city="Dallas, TX")).content.decode()
    assert "Example Library Friends" in html and "Example Closed Club" not in html


def test_any_listed_organization_is_three_taps_from_the_browse_page(client, browse_registry):
    start = client.get(browse()).content.decode()
    state = link(start, "Texas")  # tap 1
    cities = client.get(state).content.decode()
    city = link(cities, "Austin")  # tap 2
    organizations = client.get(city).content.decode()
    page = link(organizations, "Example Food Bank Inc")  # tap 3
    response = client.get(page)
    assert response.status_code == 200 and "Example Food Bank Inc" in response.content.decode()


def test_an_entry_with_no_state_or_no_city_is_still_reachable(client, browse_registry):
    start = client.get(browse()).content.decode()
    group = client.get(link(start, "Not given")).content.decode()
    page = client.get(link(group, "Nowhere")).content.decode()
    assert "Example Stateless Group" in page
    il = client.get(browse("IL")).content.decode()
    assert "Not given" in il
    nameless = client.get(link(il, "Not given")).content.decode()
    assert "No city given" in nameless
    assert "הקדש לדוגמה" in client.get(link(nameless, "No city given")).content.decode()


def test_israel_is_browsed_by_the_first_letter_of_the_city(client, browse_registry):
    response = client.get(browse("IL"))
    letters = {place["label"]: place["count"] for place in response.context["places"]}
    assert letters == {"ח": 2, "ת": 1, "Not given": 1}
    cities = client.get(link(response.content.decode(), "ח"))
    assert [p["label"] for g in cities.context["groups"] for p in g["places"]] == ["חיפה"]
    page = client.get(link(cities.content.decode(), "חיפה")).content.decode()
    assert "עמותה שנייה" in page and "Example Association" in page


# --- 50 to a page ---------------------------------------------------------------------------------


@pytest.fixture
def big_city(db):
    RegistryEntry.objects.bulk_create(
        [us(n, f"Example Group {n:03d}", "Columbus, OH") for n in range(1, 121)]
    )


def test_a_city_shows_50_to_a_page_and_links_the_pages(client, big_city):
    first = client.get(browse(region="OH", city="Columbus, OH"))
    assert len(first.context["entries"]) == 50
    html = first.content.decode()
    assert "Showing 1 to 50 of 120" in html and "Example Group 001" in html
    assert 'rel="next"' in html and 'rel="prev"' not in html
    last = client.get(link(html, "3"))
    assert [e.name for e in last.context["entries"]][0] == "Example Group 101"
    assert "Showing 101 to 120 of 120" in last.content.decode()
    middle = client.get(link(html, "2"))
    assert 'rel="prev"' in middle.content.decode() and 'rel="next"' in middle.content.decode()


def test_a_page_past_the_end_shows_the_last_and_a_bad_page_the_first(client, big_city):
    assert (
        "Showing 101 to 120"
        in client.get(browse(region="OH", city="Columbus, OH", page=99)).content.decode()
    )
    assert (
        "Showing 1 to 50"
        in client.get(browse(region="OH", city="Columbus, OH", page="x")).content.decode()
    )


def test_a_long_list_of_cities_gets_a_row_of_letters(client, db):
    RegistryEntry.objects.bulk_create(
        [us(n, f"Example Group {n}", f"{chr(65 + n % 26)}Town{n}, NE") for n in range(1, 61)]
    )
    response = client.get(browse(region="NE"))
    assert response.context["jump"] is True
    assert 'class="browse-letters"' in response.content.decode()


# --- Noindex, the market, and what is not there ----------------------------------------------------


def test_every_browse_page_is_noindex(client, browse_registry):
    for address in (
        browse(),
        browse(region="TX"),
        browse(region="TX", city="Austin, TX"),
        url("browse_start"),
    ):
        response = client.get(address)
        assert response["X-Robots-Tag"] == "noindex, nofollow"
        if response.status_code == 200:
            assert '<meta name="robots" content="noindex, nofollow">' in response.content.decode()


def test_the_start_page_opens_on_the_visitors_market(client, browse_registry):
    assert client.get(url("browse_start")).headers["Location"] == browse("US")
    client.cookies["bv_market"] = "IL"
    assert client.get(url("browse_start")).headers["Location"] == browse("IL")


def test_the_start_page_never_falls_back_to_the_other_country(client, db):
    RegistryEntry.objects.bulk_create([us(1, "Example Group", "Austin, TX")])
    client.cookies["bv_market"] = "IL"  # Israel's register is not loaded
    assert client.get(url("browse_start")).status_code == 404  # M1: not the United States' list


def test_a_page_links_the_search_and_never_the_other_country(client, browse_registry):
    for market, other in (("US", "IL"), ("IL", "US")):
        client.cookies["bv_market"] = market
        html = client.get(browse(market)).content.decode()
        assert "Rather search by name" in html and browse(other) not in html


def test_a_shared_address_of_the_other_country_still_opens_without_crossing_links(
    client, browse_registry
):
    client.cookies["bv_market"] = "US"
    response = client.get(browse("IL"))
    assert response.status_code == 200 and browse("US") not in response.content.decode()


def test_unknown_places_are_a_404(client, browse_registry):
    assert client.get(browse("FR")).status_code == 404
    assert client.get(browse(region="ZZ")).status_code == 404
    assert client.get(browse(region="TX", city="Nowhere, TX")).status_code == 404
    assert (
        client.get(browse(region="IL", city="Austin, TX")).status_code == 404
    )  # a city of another state


def test_a_country_whose_register_is_not_loaded_is_a_404(client, db):
    assert client.get(browse("US")).status_code == 404
    assert client.get(url("browse_start")).status_code == 404


def test_the_counts_come_from_the_cache_until_they_are_cleared(client, browse_registry):
    assert client.get(browse()).context["total"] == 6
    RegistryEntry.objects.bulk_create([us(8, "Example New Group", "Austin, TX")])
    assert client.get(browse()).context["total"] == 6  # counted an hour ago at most
    register.invalidate("US")
    assert client.get(browse()).context["total"] == 7
