"""Credential pages (PS1): the member page, the share choice, the public address (what it shows and what it never shows), the issuer profile, and every address answering 404 while its switch is off."""

import json
from dataclasses import replace

import pytest
from django.urls import reverse
from django.utils import translation

from apps.audience.models import PUBLIC
from apps.credentials import config, issue, jws
from apps.credentials.models import LEVEL

pytestmark = pytest.mark.django_db


@pytest.fixture
def row(on, us_member):
    return issue.issue(us_member, LEVEL, "1")


def address(row):
    return reverse("credentials_check", kwargs={"token": row.token})


def test_member_pages_need_a_login(client, on):
    assert client.get(reverse("credentials:index")).status_code == 302
    assert client.post(reverse("credentials:get")).status_code == 302
    assert client.post(reverse("credentials:present")).status_code == 302


def test_every_member_page_is_a_404_while_issuing_is_off(client, us_member, monkeypatch):
    client.force_login(us_member)
    assert client.get(reverse("credentials:index")).status_code == 404
    assert client.post(reverse("credentials:get"), {"kind": LEVEL, "code": "1"}).status_code == 404


def test_the_member_page_lists_what_can_be_got_and_is_never_cached(client, on, us_member):
    client.force_login(us_member)
    response = client.get(reverse("credentials:index"))
    assert response.status_code == 200 and "no-store" in response["Cache-Control"]
    assert "level Better Volunteer" in response.content.decode()


def test_getting_a_credential_through_the_page(client, on, us_member):
    client.force_login(us_member)
    response = client.post(reverse("credentials:get"), {"kind": LEVEL, "code": "1"}, follow=True)
    assert "Your credential is ready" in response.content.decode()
    assert us_member.credentials.count() == 1


def test_asking_for_what_was_not_earned_is_refused_politely(client, on, us_member):
    client.force_login(us_member)
    response = client.post(reverse("credentials:get"), {"kind": LEVEL, "code": "3"}, follow=True)
    assert "not available to you" in response.content.decode()
    assert us_member.credentials.count() == 0


def test_a_new_credential_is_private_until_the_member_chooses(client, row):
    assert client.get(address(row)).status_code == 404  # a visitor


def test_the_owner_sees_it_and_it_names_no_one(client, row, us_member):
    client.force_login(us_member)
    response = client.get(address(row))
    page = response.content.decode()
    facts = page[
        page.index("Credential check") :
    ]  # below the page header, which shows the signed-in account
    assert response.status_code == 200 and "This credential is valid" in page
    assert us_member.email not in facts and "ursula" not in facts.lower()
    assert response["X-Robots-Tag"] == "noindex, nofollow"


def test_a_public_credential_opens_for_a_visitor_only_with_the_verify_switch(
    client, row, monkeypatch, on
):
    row.audience = PUBLIC
    row.save()
    assert client.get(address(row)).status_code == 200
    monkeypatch.setattr(config, "settings", lambda: replace(on, verify_enabled=False))
    assert client.get(address(row)).status_code == 404


def test_the_signed_text_is_offered_only_while_valid(client, row, key_pair):
    row.audience = PUBLIC
    row.save()
    response = client.get(address(row) + "?format=jwt")
    assert response["Content-Type"].startswith("text/plain")
    ring = jws.keyring([jws.jwk(key_pair["US"].public_key())])
    assert jws.verify(response.content.decode(), ring)["iss"] == "https://bettervolunteer.org"
    row.revoked_at = row.issued_at
    row.save()
    assert b"eyJ" not in client.get(address(row) + "?format=jwt").content


def test_a_wrong_address_is_a_404(client, on):
    assert (
        client.get(reverse("credentials_check", kwargs={"token": "nonsense-token-123"})).status_code
        == 404
    )


def test_sharing_changes_who_can_open_it(client, row, us_member):
    client.force_login(us_member)
    response = client.post(
        reverse("credentials:share", kwargs={"token": row.token}), {"audience": PUBLIC}
    )
    assert response.status_code == 302
    row.refresh_from_db()
    assert row.audience == PUBLIC
    client.logout()
    assert client.get(address(row)).status_code == 200


def test_nobody_else_can_change_the_choice(client, row, django_user_model):
    other = django_user_model.objects.create_user(email="other@example.com", country="US")
    client.force_login(other)
    assert (
        client.post(
            reverse("credentials:share", kwargs={"token": row.token}), {"audience": PUBLIC}
        ).status_code
        == 404
    )


def test_issuer_profile_lists_only_public_keys(client, on, key_pair):
    response = client.get(reverse("credentials_issuer", kwargs={"code": "US"}))
    body = json.loads(response.content)
    assert body["id"] == "https://bettervolunteer.org" and len(body["jwks"]["keys"]) == 1
    assert "d" not in body["jwks"]["keys"][0] and "BEGIN" not in response.content.decode()


def test_the_other_countrys_issuer_page_is_a_404_here(client, on, settings):
    settings.BV_COUNTRY = "US"
    assert client.get(reverse("credentials_issuer", kwargs={"code": "IL"})).status_code == 404


def test_issuer_page_is_a_404_while_off(client, monkeypatch):
    assert client.get(reverse("credentials_issuer", kwargs={"code": "US"})).status_code == 404


def test_presenting_junk_through_the_page_says_so(client, on, us_member):
    client.force_login(us_member)
    response = client.post(reverse("credentials:present"), {"credential": "junk"}, follow=True)
    assert "not a credential" in response.content.decode()


def test_the_signed_text_link_shows_for_a_valid_credential(client, on, us_member, row):
    client.force_login(us_member)
    body = client.get(reverse("credentials:index")).content.decode()
    assert "?format=jwt" in body and "Valid" in body


def test_settings_privacy_links_to_credentials_only_while_issuing_is_on(
    client, on, us_member, monkeypatch
):
    client.force_login(us_member)
    link = reverse("credentials:index")
    assert link in client.get(reverse("profiles:privacy")).content.decode()
    base = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(base, issue_enabled=False))
    assert link not in client.get(reverse("profiles:privacy")).content.decode()


def test_the_member_page_shows_the_name_in_the_readers_language(client, on, us_member, row):
    client.force_login(us_member)
    with translation.override("he"):
        hebrew = issue.offers(us_member)[-1].label
    assert hebrew != issue.offers(us_member)[-1].name
    body = client.get("/he/credentials/").content.decode()
    assert hebrew in body and "level Better Volunteer" not in body
