"""The switch and limits of waivers (slice C14), read once from data/waivers.json (DRAFT; legal items 470 to 478). A file that cannot be read keeps the switch off."""

import json
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "waivers.json"
DEFAULTS = {"enabled": False, "title_max_chars": 120, "body_max_chars": 20000, "date_slack_days": 1}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def enabled():
    """The switch (OFF): waiver pages, a day that requires one and the check at joining. While it is off nothing is asked and nothing is refused."""
    return _data().get("enabled") is True


def title_max():
    return _data()["title_max_chars"]


def body_max():
    return _data()["body_max_chars"]


def date_slack():
    """Days the typed date may differ from today (one, for time zones)."""
    return _data()["date_slack_days"]
