"""The fifteen-language menu (ten on 2026-12-17, five more in BV-LANG2, 2026-12-20) (owner, 2026-12-17): every language behind the flag, the market's own first, each with its flag or the globe; a page in a draft language says it is a machine translation (owner, 2026-11-19); nothing about search or a visitor's first language changes."""

import re

import pytest
from django.conf import settings
from django.template.loader import render_to_string

from apps.core import flags, languages, markets

pytestmark = pytest.mark.django_db
ALL = {code for code, _name in settings.LANGUAGES}
NOTICE = 'class="draft-notice"'


def listed(client, path):
    return [a["code"] for a in client.get(path).context["alternates"]]


def test_the_menu_and_the_footer_list_every_language_the_markets_own_first(client):
    client.cookies["bv_market"] = "US"
    assert listed(client, "/en/")[:3] == ["en", "es", "zh-hans"]
    html = client.get("/en/").content.decode()
    for code in ALL:
        assert html.count(f'href="/{code}/" hreflang="{code}"') == 2  # the menu and the footer
    client.cookies["bv_market"] = "IL"
    assert listed(client, "/en/")[:4] == ["he", "en", "ru", "ar"]
    for market in markets.MARKETS:
        menu = markets.menu_languages(market, "en")
        assert len(menu) == len(set(menu)) and set(menu) == ALL


def test_each_link_opens_this_same_page_and_keeps_its_query(client):
    html = client.get("/en/privacy/?a=1").content.decode()
    assert 'href="/fr/privacy/?a=1"' in html and 'href="/hi/privacy/?a=1"' in html


def test_every_language_has_its_flag_and_arabic_the_globe(client):
    assert {code: flags.flag_for(code) for code in ALL} == {
        "en": "us",
        "he": "il",
        "ar": "",
        "ru": "ru",
        "es": "es",
        "fr": "fr",
        "pt-br": "br",
        "de": "de",
        "zh-hans": "cn",
        "hi": "in",
        "vi": "vn",
        "tl": "ph",
        "ko": "kr",
        "uk": "ua",
        "am": "et",
    }
    empty = render_to_string("core/_flag.html", {"name": "no-such-flag"})
    drawings = {
        render_to_string("core/_flag.html", {"name": name})
        for name in flags.LANGUAGE_FLAGS.values()
    }
    assert len(drawings) == len(flags.LANGUAGE_FLAGS) and empty not in drawings
    menu = re.search(
        r'<ul class="lang-list".*?</ul>', client.get("/en/").content.decode(), re.S
    ).group(0)
    assert menu.count('class="flag"') == 14 and menu.count('class="icon"') == 1


def test_the_menu_says_which_languages_a_person_has_checked(client, monkeypatch):
    assert "Machine translations, except: English." in client.get("/en/").content.decode()
    monkeypatch.setattr(languages, "statuses", lambda: dict.fromkeys(ALL, "live"))
    assert 'class="lang-note"' not in client.get("/en/").content.decode()


@pytest.mark.parametrize("code", sorted(ALL - {"en"}))
def test_every_page_in_a_draft_language_carries_the_notice_in_that_language(client, code):
    html = client.get(f"/{code}/privacy/").content.decode()
    strip = re.search(r'<p class="draft-notice".*?</p>', html, re.S).group(0)
    assert 'href="/en/privacy/"' in strip
    assert "machine translation" not in strip and "Read this page" not in strip
    assert client.get(f"/{code}/privacy/")["X-Robots-Tag"] == "noindex"


def test_the_notice_is_gone_once_the_language_is_live_and_never_on_english(client, he_live):
    assert NOTICE not in client.get("/he/").content.decode()
    assert NOTICE not in client.get("/en/").content.decode()
    assert NOTICE in client.get("/fr/").content.decode()


def test_listing_the_drafts_changes_nothing_for_search_or_a_first_visit(client):
    assert languages.live_languages() == ("en",)
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="fr-FR,fr;q=0.9")["Location"] == "/en/"
    head = client.get("/en/").content.decode().split("</head>")[0]
    assert 'hreflang="fr"' not in head
    assert "/fr/" not in client.get("/sitemap.xml").content.decode()
