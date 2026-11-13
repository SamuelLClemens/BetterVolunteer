"""CS4: the Countries page answers on both hosts and lists the United States and Israel with each country's product name; a one-country site shows the Countries link where the switch was, while the two-country site keeps the switch and adds the link; the page is in the sitemap and canonical to its own host; the ask card opens the waiting list on "Another country"."""

import re

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db
PAGE = "/en/countries/"
SITES = {"US": "https://bettervolunteer.org/", "IL": "https://il.bettervolunteer.org/"}


def get(path=PAGE, **extra):
    return Client().get(path, **extra)


def main(html):
    """The page's own part, without the shell's menu and footer."""
    return html.split("<main")[1].split("</main>")[0]


@pytest.mark.parametrize("code", ["US", "IL"])
def test_the_page_answers_on_each_countrys_own_site_and_lists_both_countries(settings, code):
    settings.BV_COUNTRY = code
    other = "IL" if code == "US" else "US"
    response = get()
    page = response.content.decode()
    assert response.status_code == 200
    assert "United States" in page and "Israel" in page
    assert 'lang="he" dir="rtl">עדיף להתנדב<' in page and ">Better Volunteer<" in page
    assert f'href="{SITES[other]}"' in page  # the other country is a link to its own site
    assert f'href="{SITES[code]}"' not in page and "You are on this site." in page
    assert 'class="market"' not in page and 'method="post"' not in main(page)


def test_a_site_that_still_serves_both_countries_offers_the_switch_on_the_page(settings):
    settings.BV_COUNTRY = ""
    page = main(get().content.decode())
    assert page.count('name="market"') == 1  # the country this visitor is not on: one button
    assert 'value="IL"' in page and "You are on this site." in page
    israeli = main(get(HTTP_ACCEPT_LANGUAGE="he-IL").content.decode())
    assert 'value="US"' in israeli and 'value="IL"' not in israeli


@pytest.mark.parametrize("code", ["US", "IL"])
def test_a_one_country_site_has_the_countries_link_where_the_switch_was(settings, code):
    settings.BV_COUNTRY = code
    page = get("/en/").content.decode()
    assert page.count('<p class="countries-link"><a href="/en/countries/">All countries</a>') == 2
    assert 'class="market"' not in page  # the menu and the footer


def test_the_two_country_site_keeps_the_switch_and_adds_the_link(settings):
    settings.BV_COUNTRY = ""
    page = get("/en/").content.decode()
    assert page.count('class="market"') == 2 and page.count('class="countries-link"') == 2


def test_the_address_without_a_language_leads_to_the_page():
    response = get("/countries/", follow=True)
    assert response.status_code == 200 and response.redirect_chain[0][0] == PAGE


def test_the_page_is_in_the_sitemap_and_canonical_to_its_own_host(settings):
    settings.BV_COUNTRY = "IL"
    settings.SITE_HOST = "il.bettervolunteer.org"
    assert "/en/countries/" in get("/sitemap.xml").content.decode()
    page = get().content.decode()
    assert '<link rel="canonical" href="https://il.bettervolunteer.org/en/countries/">' in page


def test_the_ask_card_opens_the_waiting_list_on_another_country():
    page = get().content.decode()
    ask = re.search(r'class="btn btn-ghost" href="([^"]+)"', page)[1]
    assert ask.endswith("/waitlist/?country=other")
    form = get(ask).content.decode()
    assert re.search(r'<option value="other"[^>]*selected', form)
    assert not re.search(r'<option value="(IL|US)"[^>]*selected', form)
    assert re.search(r'<option value="IL"[^>]*selected', get("/he/waitlist/").content.decode())


def test_the_page_uses_no_inline_style_or_script_and_reads_right_to_left_in_hebrew(settings):
    settings.BV_COUNTRY = "IL"
    page = get("/he/countries/").content.decode()
    assert '<html lang="he" dir="rtl">' in page and "מדינות" in page
    assert "style=" not in main(page) and "<script" not in main(page)
