"""The Israeli instance reads Hebrew first while Hebrew is a draft (owner, 2026-11-13): an address with no language goes to /he/ whatever the browser says, the menu starts with Hebrew and English, and the draft rules that keep Hebrew out of search stay. The United States instance and the two-market site are unchanged."""

import re

import pytest

from apps.core import languages, markets

BROWSERS = ("", "en-US,en;q=0.9", "he-IL,he;q=0.9,en;q=0.8", "ru-RU,ru;q=0.9,en;q=0.5")
HEBREW_BROWSER = "he-IL,he;q=0.9,en;q=0.8"


@pytest.fixture
def israel(settings):
    settings.BV_COUNTRY = "IL"


def bare(client, accept):
    return client.get("/", HTTP_ACCEPT_LANGUAGE=accept) if accept else client.get("/")


def menu(client, path):
    """The language codes the menu of a page lists, in order, once each."""
    found = re.findall(r'hreflang="([^"]+)" lang="', client.get(path).content.decode())
    return list(dict.fromkeys(found))


@pytest.mark.parametrize("accept", BROWSERS)
def test_the_bare_address_of_the_israeli_site_goes_to_hebrew_whatever_the_browser_says(
    client, israel, accept
):
    response = bare(client, accept)
    assert response.status_code == 302 and response["Location"] == "/he/"


def test_a_visitor_who_picks_english_gets_english_pages(client, israel):
    assert '<html lang="en" dir="ltr">' in client.get("/en/").content.decode()
    assert '<html lang="he" dir="rtl">' in client.get("/he/").content.decode()


def test_the_menu_starts_with_the_israeli_languages_on_both_pages(client, israel):
    assert menu(client, "/he/")[:4] == ["he", "en", "ru", "ar"]
    assert menu(client, "/en/")[:4] == ["he", "en", "ru", "ar"]


def test_with_the_drafts_hidden_the_menu_offers_hebrew_and_english(client, israel, drafts_hidden):
    assert menu(client, "/he/") == ["he", "en"]
    assert menu(client, "/en/") == ["he", "en"]


def test_hebrew_stays_a_draft_for_search(client, israel, db):
    assert client.get("/he/")["X-Robots-Tag"] == "noindex"
    assert languages.live_languages() == ("en",)
    assert "/he/" not in client.get("/sitemap.xml").content.decode()


@pytest.mark.parametrize("country", ["US", ""])
def test_the_united_states_instance_and_the_two_market_site_are_unchanged(
    client, settings, country, drafts_hidden
):
    settings.BV_COUNTRY = country
    assert bare(client, HEBREW_BROWSER)["Location"] == "/en/"
    assert menu(client, "/en/") == ["en"]
    assert markets.default_language("IL") == "en"


def test_only_the_flag_lets_a_draft_stand_in(client, israel, monkeypatch, drafts_hidden):
    monkeypatch.setitem(markets.config()["markets"]["IL"], "default_may_be_draft", False)
    assert bare(client, HEBREW_BROWSER)["Location"] == "/en/"
    assert menu(client, "/en/") == ["en"]


def test_the_flag_is_set_for_israel_only():
    entries = markets.config()["markets"]
    assert entries["IL"]["default_may_be_draft"] is True
    assert "default_may_be_draft" not in entries["US"]


def test_once_hebrew_is_live_the_israeli_site_still_starts_in_it(client, israel, he_live):
    assert bare(client, "en-US")["Location"] == "/he/"
    assert markets.shown_in("IL") == ("he", "en")
