"""Nonprofit and business page tests: every language renders, one primary action, and links to the other doors."""

import pytest
from django.conf import settings

CODES = [code for code, _name in settings.LANGUAGES]


@pytest.mark.parametrize("page", ["nonprofits", "businesses"])
@pytest.mark.parametrize("code", CODES)
def test_audience_pages_render_in_every_language(client, page, code):
    response = client.get(f"/{code}/{page}/")
    assert response.status_code == 200
    direction = "rtl" if code in ("he", "ar") else "ltr"
    assert f'<html lang="{code}" dir="{direction}">' in response.content.decode()


@pytest.mark.parametrize(
    ("page", "other"), [("nonprofits", "businesses"), ("businesses", "nonprofits")]
)
def test_audience_pages_link_to_the_other_doors(client, page, other):
    html = client.get(f"/en/{page}/").content.decode()
    assert 'href="/en/opportunities/"' in html
    assert f'href="/en/{other}/"' in html
    assert f'href="/en/{page}/" aria-current="page"' in html


def test_primary_action_joins_the_pilot_until_organisations_exist(client):
    html = client.get("/en/businesses/").content.decode()
    assert 'href="/en/join/?as=business"' in html
    assert "businesses join by invitation" in html
    assert "/o/new/" not in html


def test_audience_pages_accept_only_safe_methods(client):
    assert client.post("/en/nonprofits/").status_code == 405
