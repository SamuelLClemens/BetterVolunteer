"""Error pages (L3): the 404 page is branded, translated and keeps the language links useful; the 500 page renders with an empty context, so it needs no database."""

import pytest
from django.test import Client, RequestFactory
from django.utils import translation
from django.views.defaults import server_error


@pytest.mark.django_db
def test_a_missing_page_is_a_branded_404_in_the_visitors_language(client):
    english = client.get("/en/no-such-page/")
    html = english.content.decode()
    assert english.status_code == 404
    assert "We cannot find that page" in html and 'href="/en/"' in html
    assert "Better Volunteer" in html and 'class="topbar"' in html
    hebrew = client.get("/he/no-such-page/")
    assert hebrew.status_code == 404
    assert 'dir="rtl"' in hebrew.content.decode()
    assert "We cannot find that page" not in hebrew.content.decode()


@pytest.mark.django_db
@pytest.mark.usefixtures("he_live")
def test_the_404_language_links_lead_to_each_languages_home_page(client):
    client.cookies["bv_market"] = "IL"  # Hebrew is listed for the Israeli version
    html = client.get("/en/no-such-page/").content.decode()
    assert 'hreflang="he"' in html and 'href="/he/"' in html
    assert "no-such-page" not in html


def test_the_500_page_is_branded_in_the_visitors_language_and_needs_no_database():
    """No `db` fixture: any query would raise here, so the page really renders without one."""
    request = RequestFactory().get("/he/anything/")
    with translation.override("he"):
        response = server_error(request)
    html = response.content.decode()
    assert response.status_code == 500
    assert '<html lang="he" dir="rtl">' in html and "עדיף להתנדב" in html
    assert "Something went wrong" not in html and 'href="/"' in html
    assert " style=" not in html and "<script" not in html


@pytest.mark.django_db
def test_a_crash_inside_a_page_shows_the_500_page(monkeypatch):
    def crash(*args, **kwargs):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr("apps.pages.views.render", crash)
    response = Client(raise_request_exception=False).get("/en/")
    assert response.status_code == 500
    assert "Something went wrong on our side" in response.content.decode()
