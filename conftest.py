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


@pytest.fixture(autouse=True)
def _empty_memory():
    """BV-CHEAP: the visit counters and the kept pages live in this process's memory, and every test client has the same address, so each test starts with both empty."""
    from django.core.cache import caches

    for alias in ("counters", "pages"):
        caches[alias].clear()


@pytest.fixture
def he_live(monkeypatch):
    """Hebrew marked live, as it will be once L5b has translated it and a native speaker has reviewed it (data/languages.json says draft today): tests of the search and share tags, the language menu and a visitor's language need two live languages."""
    from apps.core import languages

    live = {**languages.statuses(), "he": "live"}
    monkeypatch.setattr(languages, "statuses", lambda: live)


@pytest.fixture(autouse=True)
def _languages_as_drafts(request, monkeypatch):
    """BV-LANG3 (2026-12-20) set all 14 translated languages live in data/languages.json. Most tests were written while only English was live and check the draft rules (noindex, no hreflang, notice, menu) on a draft language, so they run with every language but English a draft unless the test is marked `shipped_languages`; `apps/core/tests/test_lang3_live.py` checks the shipped values."""
    if request.node.get_closest_marker("shipped_languages"):
        return
    from apps.core import languages

    shipped = languages.statuses.__wrapped__()
    drafts = {code: ("live" if code == "en" else "draft") for code in shipped}
    monkeypatch.setattr(languages, "statuses", lambda: drafts)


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


# BV2-8: the files whose tests took 5 seconds or more each, or 35 seconds or more as a file, in the measured runs (2026-12-19). The fast tier (scripts/fast.py) runs `-m "not slow"`; CI and the full tier run them.
SLOW_FILES = (
    "apps/core/tests/test_backup.py",
    "apps/core/tests/test_cs1_guard.py",
    "apps/core/tests/test_e_mirror.py",
    "apps/core/tests/test_analytics.py",
    "apps/core/tests/test_login_beside_join.py",
    "apps/core/tests/test_sr2_scheduler.py",
    "apps/core/tests/test_ctry1_country_map.py",
    "apps/core/tests/test_analytics_urls.py",
    "apps/core/tests/test_e_map_door.py",
    "apps/core/tests/test_docs_only.py",
    "apps/core/tests/test_cs2_instance_settings.py",
    "apps/countrysplit/tests/test_command.py",
    "apps/countrysplit/tests/test_copy.py",
    "apps/media/tests/test_encode.py",
    "apps/ratings/tests/test_records_privacy.py",
)


def pytest_collection_modifyitems(config, items):
    for item in items:
        path = item.path.relative_to(Path(__file__).parent).as_posix()
        if path in SLOW_FILES or path.startswith("apps/sandbox/tests/test_seed_"):
            item.add_marker(pytest.mark.slow)
