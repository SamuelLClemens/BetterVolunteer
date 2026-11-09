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


@pytest.fixture
def he_live(monkeypatch):
    """Hebrew marked live, as it will be once L5b has translated it and a native speaker has reviewed it (data/languages.json says draft today): tests of the search and share tags, the language menu and a visitor's language need two live languages."""
    from apps.core import languages

    live = {**languages.statuses.__wrapped__(), "he": "live"}
    monkeypatch.setattr(languages, "statuses", lambda: live)
