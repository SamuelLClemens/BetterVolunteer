"""The switch and numbers of community goals (slice GM2), read once from data/goals.json (DRAFT); a file that cannot be read keeps the page off."""

import json
import logging
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "goals.json"
FALLBACK_HOURS = 500


@cache
def _data():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        if data.get("enabled") is True:
            _goal(data["default_goal_hours"])
            for value in data.get("goal_hours", {}).values():
                _goal(value)
        return data
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/goals.json cannot be read: community goals stay off", exc_info=True)
        return {}


def _goal(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("a goal is a whole number of hours, 1 or more")
    return value


def enabled():
    """The switch (OFF): /goals/ and the metro thermometers; false means a 404 and no query."""
    return _data().get("enabled") is True


def goal_hours(metro_id):
    """This month's goal for a metro, in whole hours: its own number in the file, else the default."""
    data = _data()
    return (
        data.get("goal_hours", {}).get(metro_id) or data.get("default_goal_hours") or FALLBACK_HOURS
    )
