"""Signing keys (PS1): from the environment only; the sandbox alone keeps a made-up key in a file that git ignores; the public keys never carry the private part."""

import stat

import pytest

from apps.credentials import jws, keys


def test_no_key_and_no_sandbox_means_no_key(monkeypatch, settings):
    settings.BV_SANDBOX = False
    monkeypatch.delenv("BV_CREDENTIAL_KEY_IL", raising=False)
    with pytest.raises(keys.NoKey):
        keys.private_key("IL")
    assert keys.public_jwks("IL") == []


def test_the_sandbox_keeps_one_key_in_a_private_file(monkeypatch, settings, tmp_path):
    settings.BV_SANDBOX = True
    settings.BASE_DIR = tmp_path
    monkeypatch.delenv("BV_CREDENTIAL_KEY_IL", raising=False)
    keys._sandbox_key.cache_clear()
    first = keys.private_key("IL")
    keys._sandbox_key.cache_clear()  # another process
    second = keys.private_key("IL")
    keys._sandbox_key.cache_clear()
    path = tmp_path / "sandbox.credkey-IL"
    assert jws.jwk(first.public_key()) == jws.jwk(second.public_key())
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_a_small_environment_key_is_refused(monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    weak = rsa.generate_private_key(public_exponent=65537, key_size=1024)  # noqa: S505  (weak on purpose)
    pem = weak.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    monkeypatch.setenv("BV_CREDENTIAL_KEY_US", pem)
    with pytest.raises(keys.NoKey):
        keys.private_key("US")


def test_published_keys_have_no_private_part(monkeypatch, settings, tmp_path):
    settings.BV_SANDBOX = True
    settings.BASE_DIR = tmp_path
    monkeypatch.delenv("BV_CREDENTIAL_KEY_US", raising=False)
    keys._sandbox_key.cache_clear()
    published = keys.public_jwks("US")
    keys._sandbox_key.cache_clear()
    assert published and not set(published[0]) & {"d", "p", "q", "dp", "dq", "qi"}
