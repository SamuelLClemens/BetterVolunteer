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


def test_root_redirects_to_the_visitors_language_when_it_is_live(client, he_live):
    response = client.get("/", HTTP_ACCEPT_LANGUAGE="he")
    assert response.status_code == 302
    assert response["Location"] == "/he/"


def test_root_never_guesses_a_draft_language(client):
    """Spanish is a draft (data/languages.json): a browser that asks for it is shown English (docs/LAUNCH.md D3); the address /es/ still works."""
    response = client.get("/", HTTP_ACCEPT_LANGUAGE="es, en;q=0.5")
    assert response["Location"] == "/en/"
    assert client.get("/es/").status_code == 200


def test_every_live_language_of_the_market_is_linked_from_every_page_and_no_draft_one(
    client, he_live, drafts_hidden
):
    client.cookies["bv_market"] = "IL"
    html = client.get("/en/").content.decode()
    assert 'href="/en/"' in html and 'href="/he/"' in html  # the menu and the footer
    for code in CODES:
        if code not in ("en", "he"):
            assert f'href="/{code}/"' not in html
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
    assert response["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "geolocation=(self)" in response["Permissions-Policy"]
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp


def test_pages_carry_no_inline_styles_or_scripts(client):
    html = client.get("/en/").content.decode()
    assert " style=" not in html
    assert "<script" not in html.replace("<script src=", "")


def test_static_files_carry_the_resource_policy():
    from apps.core import staticheaders

    headers = {}
    staticheaders.add_headers(headers, "css/tokens.css", "/static/css/tokens.css")
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"


def test_whitenoise_is_wired_to_the_header_function():
    from django.conf import settings

    from apps.core import staticheaders

    assert settings.WHITENOISE_ADD_HEADERS_FUNCTION is staticheaders.add_headers
