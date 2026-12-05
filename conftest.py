"""Test setup: compile translation catalogues before any test renders a page; the `he_live` fixture marks Hebrew live for the tests that need two live languages."""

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


@pytest.fixture
def he_live(monkeypatch):
    """Hebrew marked live, as it will be once L5b has translated it and a native speaker has reviewed it (data/languages.json says draft today): tests of the search and share tags, the language menu and a visitor's language need two live languages."""
    from apps.core import languages

    live = {**languages.statuses.__wrapped__(), "he": "live"}
    monkeypatch.setattr(languages, "statuses", lambda: live)
