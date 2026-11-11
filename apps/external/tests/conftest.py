"""Shared fixtures for the calendar feed tests: the switch on, a fixed feed text, and organisations in each market."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.external import config, netguard
from apps.orgs.tests.conftest import (  # noqa: F401  (fixtures shared with the organization tests)
    DETAILS,
    admin_user,
    coordinator,
    english,
    make_user,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
    waiting,
)

NOW = datetime(2030, 3, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def all_off(monkeypatch):
    """Every switch off unless a test turns one on (data/external_feeds.json holds the live setting; no test may reach a real host)."""
    monkeypatch.setattr(config, "settings", lambda: config.Settings())


@pytest.fixture
def on(monkeypatch):
    """The R1b switch on (it is off in data/external_feeds.json)."""
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), enabled=True))


def feed_text(*events, header=""):
    """A calendar file; each event is the lines between BEGIN:VEVENT and END:VEVENT."""
    body = "".join(f"BEGIN:VEVENT\r\n{e}\r\nEND:VEVENT\r\n" for e in events)
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\n{header}{body}END:VCALENDAR\r\n"


START = timezone.now().replace(
    microsecond=0
)  # fixed for the whole run: a day's id hashes its start time, so a clock that ticks between two feeds in one test would make a new day


def soon(days=5, hours=0):
    return (START + timedelta(days=days, hours=hours)).strftime("%Y%m%dT%H%M%SZ")


def event(uid, title, days=5, **extra):
    lines = [f"UID:{uid}", f"SUMMARY:{title}", f"DTSTART:{soon(days)}", f"DTEND:{soon(days, 3)}"]
    return "\r\n".join(lines + [f"{k}:{v}" for k, v in extra.items()])


@pytest.fixture
def serve(monkeypatch):
    """The network answers with `box['text']` (or raises `box['error']`); `box['asked']` lists the addresses fetched."""
    box = {"text": feed_text(event("a", "Pantry shift")), "error": None, "asked": []}

    def fetch(url):
        box["asked"].append(url)
        if box["error"]:
            raise netguard.FetchError(box["error"])
        return box["text"].encode()

    monkeypatch.setattr(netguard, "fetch", fetch)
    return box
