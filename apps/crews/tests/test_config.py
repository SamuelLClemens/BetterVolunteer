"""The switches and numbers of crews (slice SO1): the data file ships both switches off with the brief's numbers, an unreadable file keeps everything off, and the level hours only rise."""

import json
from pathlib import Path

import pytest

from apps.crews import config


@pytest.fixture
def raw():
    """The data file as written, read without the sandbox's forcing."""
    with open(config.SOURCE, encoding="utf-8") as handle:
        return json.load(handle)


def test_the_data_file_ships_both_switches_off_and_marked_draft(raw):
    assert raw["_status"].startswith("DRAFT")
    assert raw["crews_enabled"] is False and raw["buddy_enabled"] is False


def test_the_numbers_are_the_briefs(raw):
    assert (raw["min_size"], raw["max_size"], raw["hold_hours"]) == (2, 12, 24)


def test_the_level_hours_start_at_zero_and_only_rise(raw):
    hours = raw["level_hours"]
    assert hours[0] == 0 and hours == sorted(set(hours))


def test_either_switch_turns_the_held_places_on(monkeypatch):
    monkeypatch.setattr(config, "crews_enabled", lambda: False)
    monkeypatch.setattr(config, "buddy_enabled", lambda: False)
    assert not config.any_enabled()
    monkeypatch.setattr(config, "buddy_enabled", lambda: True)
    assert config.any_enabled()
    monkeypatch.setattr(config, "buddy_enabled", lambda: False)
    monkeypatch.setattr(config, "crews_enabled", lambda: True)
    assert config.any_enabled()


def test_an_unreadable_file_keeps_both_switches_off(monkeypatch):
    config._data.cache_clear()
    monkeypatch.setattr(config, "SOURCE", Path("/nonexistent/crews.json"))
    try:
        assert not config.crews_enabled() and not config.buddy_enabled()
        assert config.max_size() == 12  # the built-in numbers still answer
    finally:
        config._data.cache_clear()
