"""The Get help search records nothing about the visitor (legal item 91 (b)): signed out it runs only SELECT statements, sets no cookie, is not on the visit counter's list and loads no counter script even where the counter runs, is never cached or indexed and sends no referrer; the nonprofit's page shows its services without a counter either."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.core import analytics

from .conftest import make_service

pytestmark = pytest.mark.django_db
SEARCHES = ["", "?need=food", "?need=&metro=nyc&language=es", "?need=legal&access=wheelchair"]


@pytest.fixture
def counter_on(monkeypatch):
    """The visit counter running for the test host, so a page that is not allowed to count has something to avoid."""
    monkeypatch.setattr(
        analytics,
        "counter",
        lambda: analytics.Counter(
            endpoint="https://example.goatcounter.com/count", hosts=frozenset({"testserver"})
        ),
    )


@pytest.fixture
def stocked(all_on, nonprofit_in):
    make_service(nonprofit_in("Brooklyn Neighbors", "Brooklyn, NY"), languages=["es"])


@pytest.mark.parametrize("query", SEARCHES)
def test_a_search_only_reads(client, stocked, query):
    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("gethelp:search") + query)
    assert response.status_code == 200
    statements = [item["sql"].lstrip().upper() for item in queries.captured_queries]
    assert statements, "the search reads the database"
    assert all(sql.startswith("SELECT") for sql in statements), statements


@pytest.mark.parametrize("query", SEARCHES)
def test_a_search_sets_no_cookie_and_starts_no_session(client, stocked, query):
    response = client.get(reverse("gethelp:search") + query)
    assert not response.cookies
    assert "sessionid" not in client.cookies and "csrftoken" not in client.cookies


def test_the_search_is_not_on_the_visit_counters_list_and_loads_no_counter(
    client, stocked, counter_on
):
    assert not [name for name in analytics.COUNTED if name.startswith("gethelp:")]
    home = client.get(reverse("pages:home")).content.decode()
    assert "data-goatcounter" in home  # the counter does run for a counted page here
    for query in SEARCHES:
        response = client.get(reverse("gethelp:search") + query)
        page = response.content.decode()
        assert "goatcounter" not in page.lower() and "counter.js" not in page
        assert "goatcounter" not in response.headers.get("Content-Security-Policy", "").lower()


def test_a_nonprofits_page_with_services_loads_no_counter_either(client, all_on, org, counter_on):
    make_service(org)
    response = client.get(reverse("orgs:page", kwargs={"org": org.slug}))
    assert b"Weekly food pantry" in response.content
    assert b"goatcounter" not in response.content.lower()


@pytest.mark.parametrize("query", SEARCHES)
def test_the_answer_is_never_cached_never_indexed_and_sends_no_referrer(client, stocked, query):
    response = client.get(reverse("gethelp:search") + query)
    assert "no-store" in response["Cache-Control"]
    assert response["X-Robots-Tag"] == "noindex"
    assert response["Referrer-Policy"] == "no-referrer"


def test_a_signed_in_member_gets_the_same_page_and_the_search_is_still_read_only(
    client, stocked, volunteer
):
    client.force_login(volunteer)
    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("gethelp:search") + "?need=food")
    assert response.status_code == 200
    writes = [
        item["sql"]
        for item in queries.captured_queries
        if not item["sql"].lstrip().upper().startswith("SELECT")
    ]
    assert writes == [], "the search wrote something while a member was signed in"
