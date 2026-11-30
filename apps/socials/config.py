"""The switches and numbers of after-good socials (slice SO3), read once from data/socials.json (DRAFT; legal items 358 to 365, owner questions 366 to 369). A file that cannot be read keeps every switch off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "socials.json"
DEFAULTS = {
    "socials_enabled": False,
    "alcohol_enabled": False,
    "sponsored_enabled": False,
    "minors_enabled": False,
    "capacity_min": 4,
    "capacity_max": 40,
    "window_hours_after_day": 72,
    "lead_hours": 2,
    "pick_days_ahead": 60,
    "pick_max": 40,
    "perk_max_chars": 80,
    "place_max_chars": 80,
    "reply_keep_days": 30,
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def socials_enabled():
    """Switch 1 (OFF, items 358 and 359): a partner business hosts a social for the people of a day, and those people see it."""
    return _data().get("socials_enabled") is True


def alcohol_enabled():
    """Switch 2 (OFF, item 360): a social may say that alcohol is served."""
    return _data().get("alcohol_enabled") is True


def sponsored_enabled():
    """Switch 3 (OFF, item 361): the business's one line (a perk) is shown, as Sponsored."""
    return _data().get("sponsored_enabled") is True


def minors_enabled():
    """OFF (item 362, and 86): a member under 18 uses nothing here. No age is stored today, so nobody is a minor yet."""
    return _data().get("minors_enabled") is True


def capacity_range():
    """The fewest and the most people a host may set as the size of a social."""
    return _data()["capacity_min"], _data()["capacity_max"]


def window_hours():
    """A social starts after its day ends and at most this many hours later (72)."""
    return _data()["window_hours_after_day"]


def lead_hours():
    """A social must start at least this many hours from now (2)."""
    return _data()["lead_hours"]


def pick_days_ahead():
    return _data()["pick_days_ahead"]


def pick_max():
    return _data()["pick_max"]


def perk_max():
    return _data()["perk_max_chars"]


def place_max():
    return _data()["place_max_chars"]


def keep_days():
    """Replies are deleted this many days after the social starts (30)."""
    return _data()["reply_keep_days"]
