"""The nonprofit page (L8a): it leads with the search for your own nonprofit, then the real count, how claiming works and one primary action; the number is called an EIN in the United States and an amuta number in Israel."""

import re

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.orgs.registry import browse

PAGE = "/en/nonprofits/"
HEBREW = "/he/nonprofits/"


@pytest.fixture(autouse=True)
def _fresh_counts(db):
    cache.clear()


def order(html, *needles):
    """True when every needle is found and they come in this order."""
    spots = [html.find(needle) for needle in needles]
    return all(spot >= 0 for spot in spots) and spots == sorted(spots)


def test_the_page_leads_with_the_search_then_the_count_then_how_it_works(client, us_registry):
    html = client.get(PAGE).content.decode()
    assert order(
        html,
        '<h1 id="page-title">Find your nonprofit</h1>',
        'role="search"',
        "Listed from the official registers",
        "How it works",
        "What your nonprofit gets",
    )
    assert 'action="/en/nonprofits/find/"' in html and 'name="q"' in html


def test_the_count_is_the_real_count_of_the_loaded_registers(client, us_registry, il_registry):
    expected = browse.summary()["total"]
    assert (
        expected == 3
    )  # two US entries and one active Israeli one (a struck-off entry is not listed)
    html = client.get(PAGE).content.decode()
    assert f'<p class="register-count">{expected}</p>' in html


def test_no_search_and_no_count_while_no_register_is_loaded(client):
    html = client.get(PAGE).content.decode()
    assert 'role="search"' not in html and "register-count" not in html
    assert "Add your nonprofit by hand" in html  # the claim step falls back to registering by hand


def test_a_us_visitor_reads_ein_throughout(client, us_registry, il_registry):
    html = client.get(PAGE, HTTP_ACCEPT_LANGUAGE="en-US").content.decode()
    assert '<label for="find-q">Name or EIN</label>' in html
    assert "The register fills in your name, city and EIN." in html
    assert "city and amuta number" not in html


def test_an_israeli_visitor_reads_amuta_throughout(client, us_registry, il_registry):
    html = client.get(PAGE, HTTP_ACCEPT_LANGUAGE="he-IL").content.decode()
    assert '<label for="find-q">Name or amuta number</label>' in html
    assert "The register fills in your name, city and amuta number." in html
    assert (
        "city and EIN" not in html
    )  # the first (selected) country decides; the other shows on a change


def test_the_country_choice_carries_the_name_of_each_number(client, us_registry, il_registry):
    html = client.get(PAGE).content.decode()
    options = re.findall(r'<option value="(\w+)" data-number="([^"]+)" data-label="([^"]+)"', html)
    assert {code: (number, label) for code, number, label in options} == {
        "US": ("EIN", "Name or EIN"),
        "IL": ("amuta number", "Name or amuta number"),
    }  # each option carries its own label, so the script never builds a sentence
    assert "finder.js" in html


def test_the_hebrew_page_says_amuta_for_israel_and_ein_for_the_united_states(
    client, us_registry, il_registry
):
    html = client.get(HEBREW, HTTP_ACCEPT_LANGUAGE="he-IL").content.decode()
    assert 'dir="rtl"' in html
    assert "שם או מספר עמותה" in html  # Israel is the market of a visitor whose browser is Hebrew
    options = {
        code: (number, label)
        for code, number, label in re.findall(
            r'<option value="(\w+)" data-number="([^"]+)" data-label="([^"]+)"', html
        )
    }
    assert options == {"IL": ("מספר עמותה", "שם או מספר עמותה"), "US": ("EIN", "שם או EIN")}


def test_the_find_page_names_the_number_of_the_chosen_country(client, us_registry, il_registry):
    us = client.get("/en/nonprofits/find/?country=US").content.decode()
    il = client.get("/en/nonprofits/find/?country=IL").content.decode()
    assert "Name or EIN" in us and "Name or amuta number" in il
    assert "שם או מספר עמותה" in client.get("/he/nonprofits/find/?country=IL").content.decode()


@pytest.mark.parametrize("code", ["en", "he"])
def test_the_page_has_no_second_find_button_in_the_count_section(client, us_registry, code):
    html = client.get(f"/{code}/nonprofits/").content.decode()
    section = html.split('id="register-total-title"')[1].split("</section>")[0]
    assert "/nonprofits/find/" not in section and "/nonprofits/browse/" in section


def test_the_one_primary_action_follows_the_invitation_rule(client, us_registry):
    html = client.get(PAGE).content.decode()
    assert 'href="/en/waitlist/?as=nonprofit"' in html and "Register your nonprofit" not in html
    with override_settings(NONPROFIT_OPEN=True):  # nonprofits ahead of volunteers
        html = client.get(PAGE).content.decode()
        body = html.split("</header>")[1]  # the top bar keeps its own button for volunteers
        assert 'href="/en/o/new/?kind=nonprofit"' in body and "Request an invitation" not in body
        assert "Create your account, then register your nonprofit" in html
    with override_settings(INVITE_ONLY=False):
        assert 'href="/en/o/new/?kind=nonprofit"' in client.get(PAGE).content.decode()


def test_the_business_page_is_not_opened_by_the_nonprofit_switch(client):
    with override_settings(NONPROFIT_OPEN=True):
        html = client.get("/en/businesses/").content.decode()
    assert ">Register your business</a>" not in html and 'id="partner"' in html


def test_a_slow_register_never_takes_the_page_down(client, us_registry, monkeypatch):
    def broken():
        raise RuntimeError("registers unreadable")

    monkeypatch.setattr("apps.orgs.registry.listing.countries", broken)
    response = client.get(PAGE)
    assert response.status_code == 200 and 'role="search"' not in response.content.decode()
