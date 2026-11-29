"""The switches and numbers of the professional side (slice G11), read once from data/professional.json (DRAFT; legal items 350 to 354 and owner item 355). A file that cannot be read keeps every held switch off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "professional.json"
DEFAULTS = {
    "page_enabled": True,
    "view_enabled": False,
    "recommendations_enabled": False,
    "record_link_enabled": False,
    "link_max_days": 90,
    "link_default_days": 30,
    "links_per_member": 5,
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def page_enabled():
    """The owner's own page that builds the professional side: only they see it (ON)."""
    return _data()["page_enabled"] is True


def view_enabled():
    """Switch (OFF, legal item 350): anyone but the owner may open a member's professional page, each part by its audience."""
    return _data()["view_enabled"] is True


def recommendations_enabled():
    """Switch (OFF, legal item 351): accepted recommendations show on the professional side and on a record link."""
    return _data()["recommendations_enabled"] is True


def record_link_enabled():
    """Switch (OFF, legal items 352 to 354): a member may make, and anyone holding it may open, a record link."""
    return _data()["record_link_enabled"] is True


def number(name):
    """One of the DRAFT numbers (a whole number of at least one)."""
    value = _data()[name]
    ok = isinstance(value, int) and not isinstance(value, bool) and value >= 1
    return value if ok else DEFAULTS[name]
