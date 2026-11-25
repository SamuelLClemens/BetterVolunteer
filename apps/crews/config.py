"""The switches and numbers of crews and bring a buddy (slice SO1), read once from data/crews.json (DRAFT; legal items 197 to 203, owner questions 204 to 207). A file that cannot be read keeps both switches off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "crews.json"
DEFAULTS = {
    "crews_enabled": False,
    "buddy_enabled": False,
    "min_size": 2,
    "max_size": 12,
    "hold_hours": 24,
    "max_crews": 5,
    "max_open_shares": 3,
    "name_max_chars": 60,
    "level_hours": [0, 8, 20, 40, 70, 110, 160, 220, 300, 400],
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def crews_enabled():
    """Switch 1 (OFF): crews, their pages, their invite links and their sign-ups for a day."""
    return _data().get("crews_enabled") is True


def buddy_enabled():
    """Switch 2 (OFF): a signed-up member holds one place on their day for a friend and shares the link."""
    return _data().get("buddy_enabled") is True


def any_enabled():
    """True when either switch is on: the only time a day counts held places at all."""
    return crews_enabled() or buddy_enabled()


def min_size():
    """A crew signs up for a day only from this many members."""
    return _data()["min_size"]


def max_size():
    """The most members one crew holds (the brief: 2 to 12)."""
    return _data()["max_size"]


def hold_hours():
    """How long a crew sign-up or a buddy share holds a place (24), never past the day's start."""
    return _data()["hold_hours"]


def max_crews():
    """Crews one member may belong to at once."""
    return _data()["max_crews"]


def max_open_shares():
    """Buddy places one member may keep held at the same time."""
    return _data()["max_open_shares"]


def name_max():
    return _data()["name_max_chars"]


def level_hours():
    """Shared verified hours a crew needs for level 1, 2, 3 and so on (DRAFT; item 205)."""
    return list(_data()["level_hours"])
