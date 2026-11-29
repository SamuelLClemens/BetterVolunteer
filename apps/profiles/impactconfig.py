"""The switches and numbers of the impact digest, the Impact panel and Year in volunteering (slice IM1), read once from data/impact_panel.json (DRAFT; legal item 151 and items 250 to 255). A file that cannot be read keeps both held switches off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "impact_panel.json"
DEFAULTS = {
    "panel_enabled": True,
    "views_enabled": False,
    "reach_enabled": False,
    "digest_enabled": False,
    "digest_per_day": 20,
    "keep_free_emails": 30,
    "digest_gap_days": 25,
    "active_days": 90,
    "views_keep_days": 400,
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def panel_enabled():
    """The Impact panel and the Year page: the member's own verified hours and rows already stored (ON)."""
    return _data()["panel_enabled"] is True


def views_enabled():
    """Switch (OFF, legal item 151a): count views of a profile page as daily totals, no viewer identity."""
    return _data()["views_enabled"] is True


def reach_enabled():
    """Switch (OFF, legal item 254): tell a donor how many members their given benefits reached."""
    return _data()["reach_enabled"] is True


def digest_enabled():
    """Switch (OFF, legal item 151b): the monthly impact email."""
    return _data()["digest_enabled"] is True


def number(name):
    """One of the DRAFT numbers (a whole number, never below zero)."""
    value = _data()[name]
    return (
        value
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0
        else DEFAULTS[name]
    )
