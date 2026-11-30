"""Fixtures for the identity tests (slice ID1): the provider switched on with made-up secrets, and every network call replaced by a recorder."""

import pytest

from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the day tests)
    admin_user,
    coordinator,
    english,
    make_day,
    org,
    other_org,
    owner,
    rival,
    staff_user,
    stranger,
    volunteer,
)
from apps.identity import client, config

SECRET = "test-webhook-secret"  # made up; never a real key


@pytest.fixture
def provider_on(monkeypatch):
    monkeypatch.setenv("BV_IDENTITY_PROVIDER", "didit")
    monkeypatch.setenv("BV_DIDIT_API_KEY", "test-key")
    monkeypatch.setenv("BV_DIDIT_WORKFLOW_ID", "test-workflow")
    monkeypatch.setenv("BV_DIDIT_WEBHOOK_SECRET", SECRET)


@pytest.fixture
def calls(monkeypatch):
    """Record every call to the provider instead of opening a connection."""
    made = []

    def create(check_id, callback):
        made.append(("create", check_id, callback))
        return f"sess-{check_id}", f"{config.host()}/session/abc{check_id}"

    monkeypatch.setattr(client, "create_session", create)
    monkeypatch.setattr(client, "delete_session", lambda session: made.append(("delete", session)))
    return made


@pytest.fixture
def in_person_on(monkeypatch):
    monkeypatch.setattr(config, "in_person_on", lambda: True)
