"""Shell tests: language prefixes, text direction, language links, health check and security headers."""

import pytest
from django.conf import settings

from .head import Head

CODES = [code for code, _name in settings.LANGUAGES]


@pytest.mark.parametrize("code", CODES)
def test_home_renders_in_every_language_with_the_right_direction(client, code):
    response = client.get(f"/{code}/")
    assert response.status_code == 200
    direction = "rtl" if code in ("he", "ar") else "ltr"
    assert f'<html lang="{code}" dir="{direction}">' in response.content.decode()


def test_root_redirects_to_the_visitor_language(client):
    response = client.get("/", HTTP_ACCEPT_LANGUAGE="es")
    assert response.status_code == 302
    assert response["Location"] == "/es/"


def test_every_language_is_linked_from_every_page(client):
    html = client.get("/en/").content.decode()
    for code in CODES:
        assert (
            f'href="/{code}/"' in html
        )  # the menus and footer list every language (hreflang: only live ones, test_search_share.py)
    assert set(Head(html).alternates()) == {"en", "he", "x-default"}


def test_health_check_is_plain_and_outside_language_prefixes(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.content == b"ok"


def test_security_headers(client):
    response = client.get("/en/")
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "same-origin"
    assert "geolocation=(self)" in response["Permissions-Policy"]
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp


def test_pages_carry_no_inline_styles_or_scripts(client):
    html = client.get("/en/").content.decode()
    assert " style=" not in html
    assert "<script" not in html
