"""Nonprofit and business page tests: every language renders, one primary action (Request an invitation while sign-up is by invitation, Register once it is open), and links to the other doors."""

import pytest
from django.conf import settings
from django.test import override_settings

CODES = [code for code, _name in settings.LANGUAGES]


@pytest.mark.django_db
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
@pytest.mark.django_db
def test_audience_pages_link_to_the_other_doors(client, page, other):
    html = client.get(f"/en/{page}/").content.decode()
    assert (
        'href="/en/waitlist/?as=member">Looking to volunteer? Tell me when days open near me'
        in html
    )
    assert f'href="/en/{other}/"' in html
    assert f'href="/en/{page}/" aria-current="page"' in html


@pytest.mark.django_db
def test_primary_action_is_the_founding_partner_form_while_sign_up_is_by_invitation(client):
    html = client.get("/en/businesses/").content.decode()
    assert 'href="#partner"' in html and "Become a founding partner" in html
    assert 'id="partner"' in html and 'action="/en/waitlist/partner/"' in html
    assert ">Register your business</a>" not in html and "pilot" not in html.lower()


@pytest.mark.django_db
@override_settings(INVITE_ONLY=False)
def test_primary_action_registers_the_organization_once_sign_up_is_open(client):
    html = client.get("/en/businesses/").content.decode()
    assert 'href="/en/o/new/?kind=business"' in html and "Register your business" in html
    assert 'id="partner"' not in html and "/waitlist/partner/" not in html


@pytest.mark.django_db
def test_audience_pages_accept_only_safe_methods(client):
    assert client.post("/en/nonprofits/").status_code == 405
