"""Page tests: the Join page and every "by invitation" note offer the waiting list, the address travels in a POST and never in a URL, and the offer goes when sign-up is open to everyone."""

import re

import pytest
from django.test import override_settings

from apps.accounts.tests.conftest import BORN
from apps.waitlist.models import Entry

JOIN, LIST = "/en/join/", "/en/waitlist/"


@pytest.mark.django_db
@pytest.mark.parametrize("door", ["member", "nonprofit", "business"])
def test_the_join_page_offers_the_list_with_the_door(client, door):
    html = client.get(f"{JOIN}?as={door}").content.decode()
    assert f'href="{LIST}?as={door}"' in html and "Join the waiting list" in html
    assert 'name="prefill"' not in html  # no typed address yet, so no button that carries one


@pytest.mark.django_db
def test_a_turned_away_address_can_be_carried_to_the_list_in_a_post_and_never_in_a_url(client):
    page = client.post(
        JOIN, {"email": "stranger@example.com", "door": "business", "confirm_age": "on", **BORN}
    )
    html = page.content.decode()
    assert "open by invitation" in html and "Join the waiting list with this address" in html
    assert '<input type="hidden" name="email" value="stranger@example.com">' in html
    assert all("stranger" not in link for link in re.findall(r'href="([^"]*)"', html))
    assert (
        'action="/en/waitlist/"' in html and 'name="prefill"' in html
    )  # a POST form, the address in its body
    carried = client.post(
        LIST, {"email": "stranger@example.com", "door": "business", "prefill": "1"}
    )
    assert carried.status_code == 200 and 'value="stranger@example.com"' in carried.content.decode()
    assert '<option value="business" selected' in carried.content.decode()
    assert not Entry.objects.exists()  # showing the form keeps nothing


@pytest.mark.django_db
def test_the_passkey_join_page_offers_the_list_too(client):
    assert f'href="{LIST}' in client.get("/en/accounts/signup/passkey/").content.decode()


@pytest.mark.django_db
@override_settings(INVITE_ONLY=False)
def test_the_offer_goes_when_sign_up_is_open_to_everyone(client):
    assert "waiting list" not in client.get(JOIN).content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "door"),
    [
        ("/en/", "?as=member"),
        ("/en/nonprofits/", "?as=nonprofit"),
    ],
)
def test_the_public_pages_offer_the_list_as_a_request_for_an_invitation(client, path, door):
    html = client.get(path).content.decode()
    assert f'href="{LIST}{door}"' in html and "Request an invitation" in html


@pytest.mark.django_db
def test_the_invite_page_and_the_members_invite_note_offer_the_list(client, member):
    assert f'href="{LIST}' in client.get("/en/invite/abc123/").content.decode()
    client.force_login(member)
    assert f'href="{LIST}' in client.get("/en/people/").content.decode()


@pytest.mark.django_db
def test_the_business_page_offers_the_list_as_the_founding_partner_form(client):
    html = client.get("/en/businesses/").content.decode()
    assert 'action="/en/waitlist/partner/"' in html and 'href="#partner"' in html
    assert f'href="{LIST}?as=business"' not in html  # L6a: the form replaces the plain request
