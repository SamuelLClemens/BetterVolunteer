"""The switches and numbers of the journal, its photos, sharing and One year ago today (slice JR1), read once from data/memories.json (DRAFT; legal item 150, owner questions 330 to 336). A file that cannot be read keeps every switch off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "memories.json"
DEFAULTS = {
    "journal_enabled": False,
    "photos_enabled": False,
    "sharing_enabled": False,
    "year_ago_enabled": False,
    "minors_enabled": False,
    "no_photo_causes": [],
    "entry_max_chars": 5000,
    "entries_per_day": 20,
    "photos_per_entry": 6,
    "calm_snippet_chars": 100,
    "year_ago_max_items": 3,
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def _switch(name):
    return _data().get(name) is True


def journal_enabled():
    """Switch 1 (OFF): writing, editing and deleting private entries (item 150 (c))."""
    return _switch("journal_enabled")


def photos_enabled():
    """Switch 2 (OFF): photos in an entry (item 150 (a) and (b))."""
    return _switch("photos_enabled")


def sharing_enabled():
    """Switch 3 (OFF): an entry shared beyond Only me, and shared memories in the calm list (item 150)."""
    return _switch("sharing_enabled")


def year_ago_enabled():
    """Switch 4 (OFF): "One year ago today" on the member home (item 333)."""
    return _switch("year_ago_enabled")


def minors_enabled():
    """Switch 5 (OFF): lets a member under 18 in (item 150 (b) and 86)."""
    return _switch("minors_enabled")


def any_enabled():
    return any((journal_enabled(), photos_enabled(), sharing_enabled(), year_ago_enabled()))


def no_photo_causes():
    return tuple(c for c in _data().get("no_photo_causes", ()) if isinstance(c, str))


def _number(name):
    value = _data().get(name)
    return (
        value
        if isinstance(value, int) and not isinstance(value, bool) and value > 0
        else DEFAULTS[name]
    )


def entry_max_chars():
    return _number("entry_max_chars")


def entries_per_day():
    return _number("entries_per_day")


def photos_per_entry():
    return _number("photos_per_entry")


def calm_snippet_chars():
    return _number("calm_snippet_chars")


def year_ago_max_items():
    return _number("year_ago_max_items")
