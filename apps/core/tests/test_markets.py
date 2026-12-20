"""Markets (L5a): the visitor's market is the country they chose with the switch, else the one their browser's language and region point to, else the United States; the choice is kept in a functional cookie that only the switch writes (legal item 40), and the switch returns the visitor to their page in a language the new market offers."""

import pytest
from django.test import RequestFactory

from apps.core import markets

pytestmark = pytest.mark.django_db


def market_for(accept=None, cookie=None):
    request = RequestFactory().get("/en/", HTTP_ACCEPT_LANGUAGE=accept or "")
    if cookie is not None:
        request.COOKIES["bv_market"] = cookie
    return markets.of(request)


def test_nothing_says_where_the_visitor_is_so_the_site_is_the_united_states():
    assert market_for() == "US"
    assert markets.MARKETS == ("US", "IL") and markets.DEFAULT_MARKET == "US"


@pytest.mark.parametrize(
    ("accept", "expected"),
    [
        ("he", "IL"),  # Hebrew is Israel's default language, so it still points there
        ("he-IL,en;q=0.5", "IL"),
        ("en-IL", "IL"),  # a region of a market counts first
        ("en-US,he;q=0.5", "US"),  # the first tag that says something wins
        ("en,he;q=0.5", "IL"),  # plain English says nothing: the next tag decides
        ("en", "US"),
        (
            "ru",
            "US",
        ),  # Russian and Arabic are offered in Israel but also spoken in the United States
        ("ar-EG", "US"),
        ("es-MX,es;q=0.9", "US"),
        ("*", "US"),
    ],
)
def test_the_browsers_language_and_region_point_to_a_market_only_when_they_can(accept, expected):
    assert market_for(accept) == expected


def test_a_chosen_market_beats_the_browser_and_a_bad_cookie_is_ignored():
    assert market_for("he", cookie="US") == "US"
    assert market_for("en-US", cookie="IL") == "IL"
    assert market_for("he", cookie="FR") == "IL"
    assert market_for("", cookie="il") == "US"


def test_no_cookie_is_set_before_a_choice(client):
    """Reading any page writes nothing: not the market, and not a CSRF or session cookie either (the switch carries no token on purpose)."""
    response = client.get("/en/", HTTP_ACCEPT_LANGUAGE="he")
    assert response.status_code == 200
    assert len(response.cookies) == 0
    assert 'name="csrfmiddlewaretoken"' not in response.content.decode()


def test_the_switch_sets_the_cookie_only_for_a_known_market(client):
    response = client.post("/market/", {"market": "IL", "next": "/en/perks/"})
    assert response.status_code == 302 and response["Location"] == "/en/perks/"
    cookie = response.cookies["bv_market"]
    assert cookie.value == "IL"
    assert cookie["max-age"] == 180 * 24 * 60 * 60  # data/markets.json cookie_days
    assert cookie["samesite"] == "Lax" and cookie["httponly"] and cookie["path"] == "/"
    for bad in ("FR", "il", "", "<script>"):
        again = client.post("/market/", {"market": bad, "next": "/en/"})
        assert again.status_code == 302 and "bv_market" not in again.cookies


def test_the_choice_is_read_back_and_marked_in_the_menu(client):
    client.post("/market/", {"market": "IL", "next": "/en/"})
    context = client.get("/en/").context
    assert context["market"] == "IL" and context["market_chosen"] is True
    assert [(c["code"], c["current"]) for c in context["market_choices"]] == [
        ("US", False),
        ("IL", True),
    ]
    html = client.get("/en/settings/").content.decode()
    assert 'name="market" value="IL" aria-current="true"' in html
    assert 'value="auto"' in html  # a way back once a choice is kept


def test_no_way_back_is_offered_before_a_choice(client):
    html = client.get("/en/settings/").content.decode()
    assert 'name="market" value="US" aria-current="true"' in html and 'value="auto"' not in html


def test_the_way_back_removes_the_cookie(client):
    client.post("/market/", {"market": "IL", "next": "/en/"})
    response = client.post("/market/", {"market": "auto", "next": "/en/"})
    assert response.cookies["bv_market"]["max-age"] == 0
    assert client.get("/en/").context["market_chosen"] is False


@pytest.mark.parametrize(
    "target",
    ["//evil.example/", "https://evil.example/en/", "evil.example", "javascript:alert(1)", ""],
)
def test_a_next_address_that_leaves_the_site_goes_home_instead(client, target):
    response = client.post("/market/", {"market": "US", "next": target})
    assert response["Location"] == "/en/"


def test_the_switch_takes_post_only(client):
    assert client.get("/market/").status_code == 405


def test_the_visitor_keeps_their_language_when_the_new_market_offers_it_live(client, he_live):
    to_israel = client.post("/market/", {"market": "IL", "next": "/he/perks/?place=Haifa"})
    assert to_israel["Location"] == "/he/perks/?place=Haifa"
    to_us = client.post("/market/", {"market": "US", "next": "/he/perks/?place=Austin"})
    assert (
        to_us["Location"] == "/he/perks/?place=Austin"
    )  # every market offers every language (owner, 2026-12-20)


def test_a_draft_language_page_moves_to_the_markets_default_language(client, he_live):
    assert (
        client.post("/market/", {"market": "IL", "next": "/fr/perks/"})["Location"] == "/he/perks/"
    )
    assert (
        client.post("/market/", {"market": "US", "next": "/fr/perks/"})["Location"] == "/en/perks/"
    )


def test_while_hebrew_is_a_draft_israel_offers_english(client):
    response = client.post("/market/", {"market": "IL", "next": "/he/"})
    assert (
        response["Location"] == "/en/"
    )  # Israel's default language is the first live one it offers
    assert markets.default_language("IL") == "en"


def test_pages_vary_by_cookie_and_browser_language(client):
    vary = client.get("/en/")["Vary"]
    assert "Cookie" in vary and "Accept-Language" in vary


def test_the_cookie_is_https_only_where_the_site_is(client, settings):
    settings.SESSION_COOKIE_SECURE = True  # production (config/settings/prod.py)
    response = client.post("/market/", {"market": "US", "next": "/en/"})
    assert response.cookies["bv_market"]["secure"] is True
