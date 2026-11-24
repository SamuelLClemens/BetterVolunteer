"""Shared fixtures for messaging tests: synthetic members at example.com with verified addresses and public profiles (messaging follows the profile rule since PV1b), the switch on, and a client in a market."""

from dataclasses import replace

import pytest
from allauth.account.models import EmailAddress
from django.utils import translation

from apps.core import markets
from apps.messaging import config
from apps.profiles import services as profiles


@pytest.fixture(autouse=True)
def english():
    translation.activate("en")
    yield
    translation.deactivate()


@pytest.fixture
def on(monkeypatch):
    """The switch on (it is off in data/messaging.json)."""
    real = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(real, enabled=True))


@pytest.fixture
def off(monkeypatch):
    """The switch off, whatever data/messaging.json says."""
    real = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(real, enabled=False))


def limits(monkeypatch, **changes):
    real = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(real, enabled=True, **changes))


def member(django_user_model, name, country="US", verified=True):
    user = django_user_model.objects.create_user(
        f"{name}@example.com", display_name=name.title(), country=country
    )
    EmailAddress.objects.update_or_create(
        user=user, email=user.email, defaults={"verified": verified, "primary": True}
    )
    profiles.set_visibility(
        user, "public"
    )  # since PV1b a member writes only to a profile they may open
    return user


@pytest.fixture
def ann(db, django_user_model):
    return member(django_user_model, "ann")


@pytest.fixture
def bob(db, django_user_model):
    return member(django_user_model, "bob")


@pytest.fixture
def dana(db, django_user_model):
    return member(django_user_model, "dana", country="IL")


def handle(user):
    return profiles.profile_for(user).handle


def as_member(client, user, market="US"):
    client.force_login(user)
    client.cookies[markets.COOKIE] = market
    return client


US_NUMBER, IL_NUMBER = "990000001", "589990019"  # made-up entries of each register


@pytest.fixture
def registry(db):
    """One active entry in each register (the same made-up numbers the organization tests use)."""
    from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus  # noqa: PLC0415
    from apps.orgs.tests.conftest import _entry  # noqa: PLC0415

    active = RegistryStatus.ACTIVE
    RegistryEntry.objects.bulk_create(
        [
            _entry(
                "US",
                US_NUMBER,
                "Example Food Bank Inc",
                "Austin, TX",
                active,
                RegistryKind.PUBLIC_CHARITY,
            ),
            _entry(
                "IL",
                IL_NUMBER,
                'עמותת דוגמה (ע"ר)',
                "חיפה",
                active,
                RegistryKind.ASSOCIATION,
                "Example Association (R.A.)",
            ),
        ]
    )


def claim(owner, number=US_NUMBER, country="US", approve=True):
    """A nonprofit that claimed this register number, approved unless `approve` is false."""
    from apps.orgs import services as orgs  # noqa: PLC0415
    from apps.orgs.models import RegistryClaim  # noqa: PLC0415

    org = orgs.register(
        owner,
        {"kind": "nonprofit", "name": "Example Food Bank", "country": country, "city": "Austin"},
    )
    RegistryClaim.objects.create(org=org, country=country, identifier=number, state="matched")
    if approve:
        orgs.review(org, "approved", owner)
    return org


def publish_address(number=US_NUMBER, country="US", email="hello@example.org"):
    from django.utils import timezone  # noqa: PLC0415

    from apps.orgs.models import Enrichment  # noqa: PLC0415

    return Enrichment.objects.create(
        country=country, identifier=number, fetched_at=timezone.now(), email=email
    )
