"""Shared fixtures for waiting-list tests: a clean rate-limit cache, synthetic people at example.com, a small ceiling and the helpers that join, find the confirmation link and read the notice email count."""

import dataclasses
import re

import pytest
from django.core import mail
from django.core.cache import cache

from apps.accounts.tests.conftest import code_sent, invited, member  # noqa: F401  (fixtures shared with the account tests)
from apps.notify import mail as notices
from apps.notify.models import EmailDay
from apps.waitlist import config

JOIN = "/en/waitlist/"
FORM = {
    "email": "ada@example.com",
    "door": "member",
    "country": "IL",
    "language": "en",
    "city": "Haifa",
    "org_name": "",
    "org_number": "",
    "consent": "on",
}


@pytest.fixture(autouse=True)
def _fresh_rate_limits(db):
    # `db`: the shared cache is a database table (CACHES, config/settings/base.py), so clearing it needs the database.
    cache.clear()


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_superuser("sam@example.com")


@pytest.fixture
def ceiling(monkeypatch):
    """`ceiling(n)` sets the day's list ceiling (the notice ceiling stays at its draft 60)."""

    def set_to(number):
        monkeypatch.setattr(
            config, "settings", lambda: dataclasses.replace(real(), confirmations_per_day=number)
        )

    real = config.settings
    return set_to


def sign_up(client, email="ada@example.com", **over):
    """Post the waiting-list form as a stranger would."""
    return client.post(JOIN, {**FORM, "email": email, **over})


def confirm_path(message=None):
    """The confirmation link's path in the latest email."""
    message = message or mail.outbox[-1]
    match = re.search(r"https?://[^/\s]+(/\w\w/waitlist/confirm/[\w-]+/)", message.body)
    assert match, message.body
    return match.group(1)


def sent_today():
    row = EmailDay.objects.filter(day=notices.today()).first()
    return row.sent if row else 0


def shape(response):
    """A page's HTML with what legitimately differs per request (CSRF token, the address typed, the link's token) blanked, so two answers can be compared."""
    html = response.content.decode()
    html = re.sub(r'(csrfmiddlewaretoken" value=")[^"]+', r"\1X", html)
    html = re.sub(r"[\w.+-]+@example\.com", "ADDRESS", html)
    html = re.sub(r"/waitlist/confirm/[\w-]+/", "/waitlist/confirm/TOKEN/", html)
    return re.sub(r"waitlist%2Fconfirm%2F[\w-]+%2F", "waitlist%2Fconfirm%2FTOKEN%2F", html)
