"""Package E, door_only: off (as shipped) the country switch, its /market/ address, the cookie and the browser's language work as before; on, the menus and footer lose the switch, /market/ answers 404 to every method and writes nothing, an old choice cookie is ignored and removed, the browser's language no longer picks Israel, and the Countries page's other card is a plain link to that country's own host."""

from dataclasses import replace

import pytest
from django.test import Client

from apps.core import bridge, markets

pytestmark = pytest.mark.django_db
IL_SITE = "https://il.bettervolunteer.org/"


@pytest.fixture(autouse=True)
def two_markets(settings):
    settings.BV_COUNTRY = ""


@pytest.fixture
def on(monkeypatch):
    shipped = bridge.settings()
    monkeypatch.setattr(bridge, "settings", lambda: replace(shipped, door_only=True))


def home(client=None, **extra):
    response = (client or Client()).get("/en/", **extra)
    assert response.status_code == 200
    return response


def test_off_the_switch_and_its_address_stay_as_they_were():
    html = Client().get("/en/settings/").content.decode()
    assert html.count('class="market"') == 1 and "/market/" in html  # Settings' (BV-SEP1)
    assert Client().get("/market/").status_code == 405  # POST only, as before
    response = Client().post("/market/", {"market": "IL", "next": "/en/"})
    assert response.status_code == 302 and response.cookies[markets.COOKIE].value == "IL"


def test_off_an_old_choice_and_the_browsers_language_still_count():
    client = Client()
    client.cookies[markets.COOKIE] = "IL"
    response = home(client)
    assert response.wsgi_request._bv_market == "IL"
    assert markets.COOKIE not in response.cookies  # kept, not removed
    assert home(HTTP_ACCEPT_LANGUAGE="he-IL").wsgi_request._bv_market == "IL"


def test_on_the_menus_and_footer_have_no_switch(on):
    html = home().content.decode()
    assert html.count("/market/") == 0 and 'class="market"' not in html
    assert 'class="countries-link"' not in html  # BV-CTRY1: the map in Settings is the way across


@pytest.mark.parametrize("method", ["get", "head", "post", "put", "delete"])
def test_on_the_market_address_answers_404_and_writes_nothing(on, method):
    response = getattr(Client(), method)(
        "/market/", {"market": "IL", "next": "/en/"} if method == "post" else None
    )
    assert response.status_code == 404
    assert markets.COOKIE not in response.cookies


def test_on_an_old_choice_cookie_is_ignored_and_removed(on):
    client = Client()
    client.cookies[markets.COOKIE] = "IL"
    response = home(client)
    assert response.wsgi_request._bv_market == "US"
    gone = response.cookies[markets.COOKIE]
    assert gone.value == "" and gone["max-age"] == 0 and gone["samesite"] == "Lax"


def test_on_a_visitor_without_the_cookie_gets_no_cookie_header(on):
    assert markets.COOKIE not in home().cookies


def test_on_the_browsers_language_no_longer_picks_the_country(on):
    assert home(HTTP_ACCEPT_LANGUAGE="he-IL,he;q=0.9").wsgi_request._bv_market == "US"


def test_on_the_countries_page_links_to_the_other_countrys_own_host(on):
    html = Client().get("/en/countries/", follow=True).content.decode()
    main = html.split("<main")[1].split("</main>")[0]
    assert f'href="{IL_SITE}"' in main and 'name="market"' not in main
    assert "You are on this site." in main
