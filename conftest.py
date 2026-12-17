"""Test setup: compile translation catalogues before any test renders a page; the `he_live` fixture marks Hebrew live for the tests that need two live languages; the CS3 redirect switch is off in every test unless it asks."""

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "i18n_tool", Path(__file__).parent / "scripts" / "i18n.py"
)
_i18n = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_i18n)
_i18n.compile_all(quiet=True)


def pytest_configure(config):
    """LH2: many tests fix "today" when their file loads and compare it with dates computed later, so a run that crosses 00:00 UTC failed seven tests with no real fault. A run that starts in the last 10 minutes before midnight (the suite takes about 14 and the guards job stops at 25, so a longer wait would time out) waits for the new day first; `BV_NO_MIDNIGHT_WAIT=1` skips the wait."""
    import os
    import time
    from datetime import UTC, datetime, timedelta

    if os.environ.get("BV_NO_MIDNIGHT_WAIT"):
        return
    now = datetime.now(UTC)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=3, microsecond=0)
    wait = (midnight - now).total_seconds()
    if wait <= 10 * 60:
        time.sleep(wait)


@pytest.fixture(autouse=True)
def _country_split_redirects_off(monkeypatch):
    """CS3: the redirect switch is ON in data/countrysplit.json since the Israeli data move of 2026-12-08, so the shared site would send every Israeli page to il.bettervolunteer.org. Tests keep it off, as before the move; a test that needs it asks for the `on` fixture of its file, and `apps/countrysplit/tests/test_redirects.py` checks the shipped value."""
    from dataclasses import replace

    from apps.countrysplit import config

    shipped = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(shipped, redirects_enabled=False))


@pytest.fixture
def he_live(monkeypatch):
    """Hebrew marked live, as it will be once L5b has translated it and a native speaker has reviewed it (data/languages.json says draft today): tests of the search and share tags, the language menu and a visitor's language need two live languages."""
    from apps.core import languages

    live = {**languages.statuses.__wrapped__(), "he": "live"}
    monkeypatch.setattr(languages, "statuses", lambda: live)


@pytest.fixture
def drafts_hidden(monkeypatch):
    """`menu_drafts` OFF (the rollback in data/languages.json): the menu lists live languages only."""
    from apps.core import languages

    monkeypatch.setattr(languages, "menu_drafts", lambda: False)


@pytest.fixture(autouse=True)
def _two_market_bridge(request, monkeypatch):
    """BV-SEP1: data/bridge.json ships `door_only` ON (the United States site has no country switch). Most tests were written for the two-market site and its switch, so they run with it OFF unless the test is marked `shipped_bridge`."""
    if request.node.get_closest_marker("shipped_bridge"):
        return
    from dataclasses import replace

    from apps.core import bridge

    shipped = bridge.settings()
    monkeypatch.setattr(bridge, "settings", lambda: replace(shipped, door_only=False))
