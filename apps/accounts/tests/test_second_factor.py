"""Authenticator-app and passkey tests: an extra step after the link for app users only, recovery codes, encryption at rest, the passkey host."""

import secrets

import pytest
from allauth.account.internal.flows.login import AUTHENTICATION_METHODS_SESSION_KEY
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    generate_totp_secret,
    hotp_value,
    yield_hotp_counters_from_time,
)
from django.core import mail
from django.core.cache import cache

from apps.accounts import crypto
from apps.accounts.adapter import MfaAdapter
from apps.accounts.tests.test_sign_in_link import ask, link_in, signed_in

AUTHENTICATE = "/en/accounts/2fa/authenticate/"


def totp_code(secret):
    counters = list(yield_hotp_counters_from_time())
    return format_hotp_value(hotp_value(secret, counters[len(counters) // 2]))


@pytest.fixture
def app_user(member):
    secret = generate_totp_secret()
    TOTP.activate(member, secret)
    RecoveryCodes.activate(member)
    cache.clear()
    return member, secret


def follow_link(client, user):
    ask(client, user.email)
    return client.post(link_in(mail.outbox[-1]).split("?")[0])


@pytest.mark.django_db
def test_a_person_with_only_passkeys_goes_straight_in_after_the_link(client, member):
    Authenticator.objects.create(
        user=member, type=Authenticator.Type.WEBAUTHN, data={"name": "Passkey 1"}
    )
    response = follow_link(client, member)
    assert response["Location"] == "/en/home/"
    assert signed_in(client)


@pytest.mark.django_db
def test_an_app_user_must_enter_the_app_code_after_the_link(client, app_user):
    user, secret = app_user
    response = follow_link(client, user)
    assert response["Location"] == AUTHENTICATE
    assert not signed_in(client)
    page = client.get(AUTHENTICATE)
    assert page.status_code == 200
    wrong = client.post(AUTHENTICATE, {"code": "000000"})
    assert wrong.status_code == 200
    assert not signed_in(client)
    right = client.post(AUTHENTICATE, {"code": totp_code(secret)})
    assert right.status_code == 302
    assert signed_in(client)


@pytest.mark.django_db
def test_a_recovery_code_stands_in_for_a_lost_phone_once(client, app_user):
    user, _secret = app_user
    code = RecoveryCodes(
        Authenticator.objects.get(user=user, type="recovery_codes")
    ).get_unused_codes()[0]
    follow_link(client, user)
    assert client.post(AUTHENTICATE, {"code": code}).status_code == 302
    assert signed_in(client)
    client.post("/en/accounts/logout/")
    mail.outbox.clear()
    follow_link(client, user)
    again = client.post(AUTHENTICATE, {"code": code})
    assert again.status_code == 200
    assert not signed_in(client)


@pytest.mark.django_db
def test_the_app_secret_and_recovery_seed_are_encrypted_in_the_database(app_user):
    user, secret = app_user
    stored = Authenticator.objects.get(user=user, type="totp").data["secret"]
    assert stored != secret and secret not in stored
    assert crypto.decrypt(stored) == secret
    seed = Authenticator.objects.get(user=user, type="recovery_codes").data["seed"]
    assert crypto.decrypt(seed)


def test_encrypted_values_survive_a_secret_key_rotation(settings):
    old_key, new_key = secrets.token_hex(24), secrets.token_hex(24)
    settings.SECRET_KEY = old_key
    stored = crypto.encrypt("JBSWY3DPEHPK3PXP")
    settings.SECRET_KEY, settings.SECRET_KEY_FALLBACKS = new_key, [old_key]
    assert crypto.decrypt(stored) == "JBSWY3DPEHPK3PXP"


@pytest.mark.django_db
def test_passkeys_belong_to_the_configured_name_not_the_host(rf, settings):
    from allauth.core import context

    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"
    with context.request_context(rf.get("/", HTTP_HOST="localhost")):
        entity = MfaAdapter().get_public_key_credential_rp_entity()
    assert entity["id"] == "bettervolunteer.org"
    settings.WEBAUTHN_RP_ID = None
    with context.request_context(rf.get("/", HTTP_HOST="localhost")):
        assert MfaAdapter().get_public_key_credential_rp_entity()["id"] == "localhost"


@pytest.mark.django_db
def test_a_signed_in_member_can_set_up_the_app_and_gets_recovery_codes(client, member):
    ask(client, member.email)
    client.post(link_in(mail.outbox[-1]).split("?")[0])
    page = client.get("/en/accounts/2fa/totp/activate/")
    assert page.status_code == 200
    secret = page.context["form"].secret
    assert "data:image/svg+xml" in page.content.decode()
    done = client.post("/en/accounts/2fa/totp/activate/", {"code": totp_code(secret)})
    assert done.status_code == 302
    assert Authenticator.objects.filter(user=member, type="totp").exists()
    assert Authenticator.objects.filter(user=member, type="recovery_codes").exists()
    assert client.get("/en/settings/").status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path",
    [
        "/en/accounts/2fa/totp/activate/",
        "/en/accounts/2fa/webauthn/add/",
        "/en/accounts/2fa/recovery-codes/generate/",
    ],
)
def test_changing_how_you_sign_in_needs_a_recent_sign_in(client, member, path, settings):
    follow_link(client, member)
    assert client.get(path).status_code in (200, 302, 404)
    assert signed_in(client)
    session = client.session
    session["signed_in_at"] -= settings.SECURITY_CHANGE_SIGN_IN_SECONDS + 1
    session.save()
    response = client.get(path)
    assert response.status_code == 302
    assert response["Location"].startswith("/en/login/?next=")
    assert not signed_in(client)


@pytest.mark.django_db
def test_settings_offers_each_way_in_and_shows_the_app_state(client, member):
    ask(client, member.email)
    client.post(link_in(mail.outbox[-1]).split("?")[0])
    page = client.get("/en/settings/").content.decode()
    assert "/en/accounts/2fa/totp/activate/" in page and "/en/accounts/2fa/webauthn/" in page
    TOTP.activate(member, generate_totp_secret())
    RecoveryCodes.activate(member)
    page = client.get("/en/settings/").content.decode()
    assert "/en/accounts/2fa/totp/deactivate/" in page
    assert "/en/accounts/2fa/recovery-codes/" in page
    assert "/en/accounts/2fa/totp/activate/" not in page


@pytest.mark.django_db
def test_recovery_codes_page_lists_codes_and_the_app_can_be_turned_off(client, app_user):
    user, secret = app_user
    follow_link(client, user)
    client.post(AUTHENTICATE, {"code": totp_code(secret)})
    codes = client.get("/en/accounts/2fa/recovery-codes/").content.decode()
    first = RecoveryCodes(
        Authenticator.objects.get(user=user, type="recovery_codes")
    ).get_unused_codes()[0]
    assert first in codes
    assert client.get("/en/accounts/2fa/totp/deactivate/").status_code == 200
    assert client.post("/en/accounts/2fa/totp/deactivate/").status_code == 302
    assert not Authenticator.objects.filter(user=user, type="totp").exists()


@pytest.mark.django_db
def test_the_old_two_factor_address_opens_settings(client, member):
    response = client.get("/en/accounts/2fa/")
    assert response.status_code == 302 and response["Location"] == "/en/settings/"


@pytest.mark.django_db
def test_the_export_says_whether_an_authenticator_app_is_set_up(app_user):
    from apps.accounts import services

    user, _secret = app_user
    assert services.export_data(user)["authenticator_app"] is True
    assert "secret" not in str(services.export_data(user))


@pytest.mark.django_db
def test_guessing_the_app_code_is_rate_limited(client, app_user):
    user, secret = app_user
    follow_link(client, user)
    for _ in range(8):
        client.post(AUTHENTICATE, {"code": "000000"})
    client.post(AUTHENTICATE, {"code": totp_code(secret)})
    assert not signed_in(client)


def age_sign_in(client, seconds):
    """Make the session look `seconds` older, in our record and in allauth's."""
    session = client.session
    session["signed_in_at"] -= seconds
    for record in session[AUTHENTICATION_METHODS_SESSION_KEY]:
        record["at"] -= seconds
    session.save()


@pytest.fixture
def passkey_user(member, monkeypatch):
    """A person with a saved passkey (a stand-in row: the registration page only needs to list none to exclude)."""
    Authenticator.objects.create(
        user=member, type=Authenticator.Type.WEBAUTHN, data={"name": "Passkey 1"}
    )
    monkeypatch.setattr("allauth.mfa.webauthn.internal.auth.get_credentials", lambda user: [])
    return member


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path", ["/en/accounts/2fa/webauthn/add/", "/en/accounts/2fa/totp/activate/"]
)
def test_a_person_with_a_passkey_can_add_a_way_in_for_fifteen_minutes(client, passkey_user, path):
    """allauth alone asks such a person to retype a password after five minutes; nobody here has one."""
    follow_link(client, passkey_user)
    age_sign_in(client, 400)
    response = client.get(path)
    assert response.status_code == 200
    assert signed_in(client)


@pytest.mark.django_db
def test_the_password_page_is_never_a_way_to_confirm_a_sign_in(client, passkey_user):
    follow_link(client, passkey_user)
    response = client.get("/en/accounts/reauthenticate/?next=/en/accounts/2fa/webauthn/add/")
    assert response.status_code == 302
    assert response["Location"].startswith(
        "/en/login/?next=%2Fen%2Faccounts%2F2fa%2Fwebauthn%2Fadd%2F"
    )
    assert not signed_in(client)
    again = client.get("/en/accounts/reauthenticate/?next=https://evil.example/")
    assert "evil" not in again["Location"]


@pytest.mark.django_db
def test_a_leftover_password_does_not_send_anyone_to_a_password_page(client, member):
    """The log showed an account with a usable password it never chose; allauth then asks for that password."""
    member.set_password(secrets.token_urlsafe(16))
    member.save()
    follow_link(client, member)
    age_sign_in(client, 400)
    assert client.get("/en/accounts/2fa/webauthn/add/").status_code == 200
    age_sign_in(client, 600)  # now past our quarter hour
    response = client.get("/en/accounts/2fa/webauthn/add/")
    assert response.status_code == 302 and response["Location"].startswith("/en/login/?next=")
