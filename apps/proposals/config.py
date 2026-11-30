"""The switch and limits of event proposals (slice EV1), read once from data/proposals.json (DRAFT). A file that cannot be read keeps the switch off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "proposals.json"
DEFAULTS = {
    "enabled": False,
    "max_open_per_person": 3,
    "title_max_chars": 120,
    "description_max_chars": 2000,
    "min_notice_days": 3,
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def enabled():
    """The switch (OFF): proposal pages, the risk tick at joining and the report button. While it is off nothing is asked and nothing is refused."""
    return _data().get("enabled") is True


def max_open():
    return _data()["max_open_per_person"]


def title_max():
    return _data()["title_max_chars"]


def description_max():
    return _data()["description_max_chars"]


def min_notice_days():
    return _data()["min_notice_days"]
