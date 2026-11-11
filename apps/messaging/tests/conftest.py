"""Shared fixtures for messaging tests: synthetic members at example.com with verified addresses, the switch on, and a client in a market."""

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
    profiles.profile_for(user)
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
