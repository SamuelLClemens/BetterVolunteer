"""Shared fixtures for account tests: a clean rate-limit cache, invited addresses and the code from the latest email."""

import re

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import cache

from apps.accounts.models import Invitation, User

# The three date-of-birth boxes of an adult, for posting the Join form (a made-up date).
BORN = {"birth_date_day": "1", "birth_date_month": "1", "birth_date_year": "1990"}


@pytest.fixture(autouse=True)
def _fresh_rate_limits(db):
    """The limits live in the database cache table (settings CACHES), so clearing them needs the database."""
    cache.clear()


@pytest.fixture
def invited():
    return Invitation.objects.create(email="ada@example.com").email


@pytest.fixture
def member(db):
    user = User.objects.create_user("grace@example.com", display_name="Grace")
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    return user


@pytest.fixture
def code_sent():
    """The sign-in or verification code in the latest email (a line of capitals, digits and a dash)."""

    def read():
        assert mail.outbox, "no email was sent"
        match = re.search(r"^([A-Z0-9]{4}-?[A-Z0-9]{4}|[A-Z0-9]{6})$", mail.outbox[-1].body, re.M)
        assert match, mail.outbox[-1].body
        return match.group(1)

    return read
