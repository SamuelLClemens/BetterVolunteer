"""Secret key rotation tests: DJANGO_SECRET_KEY_FALLBACKS feeds SECRET_KEY_FALLBACKS, and what was made under a retired key (authenticator secrets, sessions) still opens."""

import importlib.util
import secrets
from pathlib import Path

import pytest
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from cryptography.fernet import InvalidToken
from django.conf import settings as live_settings
from django.core import mail
from django.test import Client

from apps.accounts import crypto
from apps.accounts.tests.test_second_factor import AUTHENTICATE, totp_code
from apps.accounts.tests.test_sign_in_link import ask, link_in, signed_in

ENV = ("DJANGO_SECRET_KEY", "DJANGO_SECRET_KEY_FALLBACKS")


def base_settings(monkeypatch, **env):
    """config/settings/base.py read again under this environment, as its own module: the live settings stay as they are."""
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    path = Path(live_settings.BASE_DIR) / "config" / "settings" / "base.py"
    spec = importlib.util.spec_from_file_location("base_settings_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rotate(settings, monkeypatch, old_key, new_key):
    """What an operator does: the new key becomes DJANGO_SECRET_KEY and the old one moves into DJANGO_SECRET_KEY_FALLBACKS."""
    loaded = base_settings(
        monkeypatch, DJANGO_SECRET_KEY=new_key, DJANGO_SECRET_KEY_FALLBACKS=old_key
    )
    settings.SECRET_KEY, settings.SECRET_KEY_FALLBACKS = (
        loaded.SECRET_KEY,
        loaded.SECRET_KEY_FALLBACKS,
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, []),  # not set: nothing retired
        ("", []),
        (" , ", []),
        ("old-key-one", ["old-key-one"]),
        ("old-key-one, old-key-two ,,", ["old-key-one", "old-key-two"]),
    ],
)
def test_the_fallbacks_are_a_comma_separated_environment_variable(monkeypatch, value, expected):
    env = {} if value is None else {"DJANGO_SECRET_KEY_FALLBACKS": value}
    assert base_settings(monkeypatch, **env).SECRET_KEY_FALLBACKS == expected


def test_a_secret_made_under_the_old_key_opens_once_that_key_is_a_fallback(settings, monkeypatch):
    old_key, new_key = secrets.token_urlsafe(50), secrets.token_urlsafe(50)
    settings.SECRET_KEY = old_key
    stored = crypto.encrypt("JBSWY3DPEHPK3PXP")
    rotate(settings, monkeypatch, old_key, new_key)
    assert settings.SECRET_KEY == new_key and settings.SECRET_KEY_FALLBACKS == [old_key]
    assert crypto.decrypt(stored) == "JBSWY3DPEHPK3PXP"
    assert crypto.decrypt(crypto.encrypt("new-secret")) == "new-secret"  # new ones use the new key
    settings.SECRET_KEY_FALLBACKS = []  # without the fallback the old secret would be lost
    with pytest.raises(InvalidToken):
        crypto.decrypt(stored)


@pytest.mark.django_db
def test_a_member_with_the_app_still_signs_in_after_the_key_rotates(
    client, member, settings, monkeypatch
):
    old_key, new_key = secrets.token_urlsafe(50), secrets.token_urlsafe(50)
    settings.SECRET_KEY = old_key
    secret = generate_totp_secret()
    TOTP.activate(member, secret)  # stored encrypted under the old key
    rotate(settings, monkeypatch, old_key, new_key)
    ask(client, member.email)
    assert client.post(link_in(mail.outbox[-1]).split("?")[0])["Location"] == AUTHENTICATE
    client.post(AUTHENTICATE, {"code": totp_code(secret)})
    assert signed_in(client)


@pytest.mark.django_db
def test_a_signed_in_member_stays_signed_in_only_while_the_old_key_is_a_fallback(
    client, member, settings, monkeypatch
):
    old_key, new_key = secrets.token_urlsafe(50), secrets.token_urlsafe(50)
    settings.SECRET_KEY = old_key
    other = Client()  # a second browser, signed in under the old key too
    other.force_login(member)
    client.force_login(member)
    rotate(settings, monkeypatch, old_key, new_key)
    assert client.get("/en/home/").status_code == 200  # the fallback keeps the session valid
    settings.SECRET_KEY_FALLBACKS = []  # what a rotation without the fallback does to everyone else
    assert other.get("/en/home/").status_code == 302
