"""Fixtures for credentials tests: a signing key for each country generated for each run (never a stored key), all four switches on, and members of each country with enough verified hours for level 1 (8 hours) and a badge-free record."""

from dataclasses import replace

import pytest
from cryptography.hazmat.primitives import serialization

from apps.credentials import config, jws
from apps.quests.tests.conftest import (  # noqa: F401  (shared fixtures: the clock and the nonprofit with its people)
    NOW,
    admin_user,
    clock,
    coordinator,
    english,
    hour,
    org,
    owner,
    staff_user,
)


def pem_of(key):
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")


@pytest.fixture(scope="session")
def key_pair():
    return {"US": jws.generate_key(), "IL": jws.generate_key()}


@pytest.fixture
def on(monkeypatch, key_pair):
    """Every switch on; each country's private key in the environment; each country's public key in the trusted list (as the founder would write it)."""
    for code, key in key_pair.items():
        monkeypatch.setenv(f"BV_CREDENTIAL_KEY_{code}", pem_of(key).replace("\n", "\\n"))
    base = config.settings()
    issuers = {
        code: config.Issuer(entry.id, (jws.jwk(key_pair[code].public_key()),))
        for code, entry in base.issuers.items()
    }
    changed = replace(
        base,
        issue_enabled=True,
        recognition_enabled=True,
        verify_enabled=True,
        minors_enabled=False,
        issuers=issuers,
    )
    monkeypatch.setattr(config, "settings", lambda: changed)
    return changed


def make_member(django_user_model, name, country, org_, hours=8):
    user = django_user_model.objects.create_user(email=f"{name}@example.com", country=country)
    if hours:
        hour(user, org_, NOW.date(), minutes=hours * 60)
    return user


@pytest.fixture
def us_member(db, django_user_model, org):  # noqa: F811
    return make_member(django_user_model, "ursula", "US", org)


@pytest.fixture
def il_member(db, django_user_model, org):  # noqa: F811
    return make_member(django_user_model, "ilan", "IL", org)
