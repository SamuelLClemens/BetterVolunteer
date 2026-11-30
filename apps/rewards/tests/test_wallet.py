"""Wallet pass (D6): the payload is well formed (dummy, non-secret values), the signature verifies, the switches hide everything, and the pass data is wallet-neutral."""

import base64
import json

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.urls import reverse

from apps.core import paper
from apps.credentials import jws
from apps.levels import services as levels
from apps.rewards import googlewallet, passdata, wallet, walletconfig

pytestmark = pytest.mark.django_db
ISSUER = "3388000000000000001"  # a made-up issuer id
EMAIL = "pass-test@example.iam.gserviceaccount.com"  # a made-up account
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)  # made here, never stored
PEM = KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
LOGO = "https://example.com/logo.png"


def link_for(token):
    return f"https://example.com/p/{token}/"


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv(walletconfig.ENV_ISSUER, ISSUER)
    monkeypatch.setenv(walletconfig.ENV_EMAIL, EMAIL)
    monkeypatch.setenv(walletconfig.ENV_KEY, PEM.replace("\n", "\\n"))


@pytest.fixture
def on(monkeypatch, env):
    monkeypatch.setattr(
        walletconfig,
        "settings",
        lambda: walletconfig.Settings(google_enabled=True, origins=("https://example.com",)),
    )
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings(card_print_enabled=True))


def pass_of(user):
    return passdata.build(user, link_for, "Test program", "#112233")


def decode(jwt):
    head, body, _sig = jwt.split(".")
    return json.loads(jws.b64d(head)), json.loads(jws.b64d(body))


def test_shipped_switches_are_off():
    walletconfig.settings.cache_clear()
    assert walletconfig.settings().google_enabled is False
    assert walletconfig.settings().apple_enabled is False
    assert wallet.available() == []


def test_pass_data_has_no_level_hours_or_status(volunteer):
    data = pass_of(volunteer)
    assert data.serial == levels.card_for(volunteer).number
    assert data.barcode.startswith("https://example.com/p/")
    assert not {"level", "hours", "active"} & set(vars(data))


def test_claims_are_well_formed(volunteer, env):
    creds = walletconfig.google_credentials()
    body = googlewallet.claims(
        creds, pass_of(volunteer), "bv_card", LOGO, ["https://example.com"], now=1
    )
    assert body["iss"] == EMAIL and body["aud"] == "google" and body["typ"] == "savetowallet"
    assert body["origins"] == ["https://example.com"] and body["iat"] == 1
    cls = body["payload"]["loyaltyClasses"][0]
    obj = body["payload"]["loyaltyObjects"][0]
    assert cls["id"] == f"{ISSUER}.bv_card" and obj["classId"] == cls["id"]
    assert obj["id"] == f"{ISSUER}.{obj['accountId']}" and obj["state"] == "ACTIVE"
    assert obj["barcode"]["type"] == "QR_CODE" and obj["barcode"]["value"].startswith("https://")
    assert cls["programLogo"]["sourceUri"]["uri"] == LOGO


def test_jwt_is_rs256_and_verifies(volunteer, env):
    creds = walletconfig.google_credentials()
    url = googlewallet.save_link(
        creds, pass_of(volunteer), "bv_card", LOGO, ["https://example.com"], now=1
    )
    assert url.startswith(googlewallet.SAVE_URL)
    jwt = url[len(googlewallet.SAVE_URL) :]
    head, body = decode(jwt)
    assert head == {"alg": "RS256", "typ": "JWT"}
    signed, signature = jwt.rsplit(".", 1)
    KEY.public_key().verify(  # raises if the test key did not sign it
        jws.b64d(signature), signed.encode("ascii"), padding.PKCS1v15(), hashes.SHA256()
    )
    assert body["payload"]["loyaltyObjects"]


def test_missing_or_bad_credentials_make_no_pass(volunteer, monkeypatch):
    for name in (walletconfig.ENV_ISSUER, walletconfig.ENV_EMAIL, walletconfig.ENV_KEY):
        monkeypatch.delenv(name, raising=False)
    assert walletconfig.google_credentials() is None
    with pytest.raises(googlewallet.NoCredentials):
        googlewallet.save_link(None, pass_of(volunteer), "x", LOGO, [])
    with pytest.raises(googlewallet.NoCredentials) as caught:
        googlewallet.save_link((ISSUER, EMAIL, "not a key"), pass_of(volunteer), "x", LOGO, [])
    assert "not a key" not in str(caught.value)


def test_switch_off_hides_everything(client, volunteer, env, monkeypatch):
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings(card_print_enabled=True))
    client.force_login(
        volunteer
    )  # environment is set and print is on, only the wallet switch is off
    assert b"Google Wallet" not in client.get(reverse("levels:card")).content
    assert client.post(reverse("rewards:wallet_google")).status_code == 404


def test_each_requirement_is_needed(client, volunteer, on, monkeypatch):
    client.force_login(volunteer)
    monkeypatch.delenv(walletconfig.ENV_KEY)
    assert client.post(reverse("rewards:wallet_google")).status_code == 404
    monkeypatch.setenv(walletconfig.ENV_KEY, PEM.replace("\n", "\\n"))
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings())
    assert client.post(reverse("rewards:wallet_google")).status_code == 404


def test_button_and_redirect_when_on(client, volunteer, on):
    client.force_login(volunteer)
    page = client.get(reverse("levels:card"))
    assert b"Add to Google Wallet" in page.content and b"csrfmiddlewaretoken" in page.content
    response = client.post(reverse("rewards:wallet_google"))
    assert response.status_code == 302 and response["Location"].startswith(googlewallet.SAVE_URL)
    assert client.get(reverse("rewards:wallet_google")).status_code == 405


def test_signed_out_goes_to_login(client, on):
    response = client.post(reverse("rewards:wallet_google"))
    assert response.status_code == 302 and "login" in response["Location"].lower()


def test_key_never_in_the_page_or_link(client, volunteer, on):
    client.force_login(volunteer)
    response = client.post(reverse("rewards:wallet_google"))
    assert "PRIVATE KEY" not in response["Location"]
    assert base64.b64encode(PEM.encode()).decode()[:20] not in response["Location"]
