"""BV-HDR1: the header's language button (a flag and the code) and Settings button; the country switch is not in the language menu and the other country is shown only by the map at the bottom of Settings (BV-CTRY1, tests in test_ctry1_country_map.py)."""

import re

import pytest

from apps.core import flags

pytestmark = pytest.mark.django_db


def _menu(html, menu_id):
    match = re.search(rf'<div id="{menu_id}".*?</div>', html, re.S)
    return match.group(0) if match else ""


def test_a_visitor_sees_both_buttons_with_names_and_the_language_code(client):
    html = client.get("/en/").content.decode()
    assert re.search(r'class="lang-btn"[^>]*aria-label="EN, Language"', html)
    assert 'class="flag"' in html
    assert re.search(r'<a class="tool-btn" href="/en/settings/" aria-label="Settings"', html)
    assert 'popovertarget="settings-menu"' not in html


def test_a_signed_in_person_sees_both_buttons_and_keeps_the_account_menu(client, volunteer):
    client.force_login(volunteer)
    html = client.get("/en/settings/").content.decode()
    assert 'class="lang-btn"' in html and 'class="account"' in html
    assert re.search(
        r'<a class="tool-btn" href="/en/[^"]*settings[^"]*" aria-label="Settings"', html
    )
    assert "Log out" in html


def test_the_language_menu_lists_languages_only(client):
    menu = _menu(client.get("/en/").content.decode(), "lang-menu")
    assert 'class="lang-list"' in menu
    assert "<form" not in menu and "market" not in menu and "Country" not in menu


def test_hebrew_header_keeps_the_same_controls(client, he_live):
    html = client.get("/he/").content.decode()
    assert (
        re.search(r'class="lang-btn"[^>]*aria-label="HE, ', html) and 'href="/he/settings/"' in html
    )


def test_the_flag_follows_the_language_not_the_country(client, settings, he_live):
    for country in ("IL", "US"):
        settings.BV_COUNTRY = country
        en = _button(client.get("/en/").content.decode())
        he = _button(client.get("/he/").content.decode())
        assert "#b22234" in en and "#0038b8" not in en  # United States flag
        assert "#0038b8" in he and "#b22234" not in he  # Israel flag


def _button(html):
    match = re.search(r'<button class="lang-btn".*?</button>', html, re.S)
    return match.group(0)


def test_a_language_without_a_flag_shows_the_globe_and_its_code(client):
    html = client.get("/es/").content.decode()
    button = _button(html)
    assert "<img" not in button and 'class="flag"' not in button and "#i-globe" in button
    assert "<span>ES</span>" in button


def test_the_flag_choice_is_one_table():
    assert (
        flags.flag_for("en") == "us"
        and flags.flag_for("he") == "il"
        and flags.flag_for("en-us") == "us"
    )
    assert flags.flag_for("ar") == "" and flags.flag_for("xx") == ""
