"""The switches, limits and quest list of the quests feature, read once from data/quests.json (DRAFT); a file that cannot be read means the feature stays off."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "quests.json"


@dataclass(frozen=True)
class Settings:
    enabled: bool = False  # the whole feature: pages, member home card
    minors_enabled: bool = False  # a member aged 13 to 17 may use it (legal item 86)
    share_enabled: bool = False  # the share card and links of the level-up page
    daily_cap_minutes: int = 480  # one person's verified minutes of one date that count
    explorer_at: int = 5  # stamped causes that make an Explorer
    level_up_days: int = 14  # how long the member home shows a level just reached
    show_ahead_days: int = 30  # how soon before its window a seasonal quest shows
    anomaly_target_percent: int = 2  # verified hours on a day above the cap, at most
    first_steps: tuple = ()
    seasonal: tuple = ()
    skills: tuple = ()
    next_day_enabled: bool = False  # V2: the "your next day" email (legal item 620)
    next_day_per_day: int = 20  # next-day emails made in one day, however many runs
    next_day_keep_free_emails: int = 30  # the last emails of the daily ceiling it never takes
    next_day_gap_days: int = 14  # at least this long between two next-day emails to a member
    next_day_after_days: int = 3  # a verified hour decided this recently brings one
    milestones: tuple = ()  # between level 5 and level 10 (V1); milestones.py checks each one


def _items(data, key):
    """An optional list; a missing or malformed one is empty, so it never turns the feature off."""
    value = data.get(key, ())
    return (
        tuple(item for item in value if isinstance(item, dict)) if isinstance(value, list) else ()
    )


def _optional(data, key):
    """A number added after GM1: missing means the default; a malformed one turns the feature off like any other."""
    return _count(data, key) if key in data else getattr(Settings, key)


def _count(data, key):
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{key} must be a whole number of 1 or more")
    return value


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            enabled=data["enabled"] is True,
            minors_enabled=data["minors_enabled"] is True,
            share_enabled=data["share_enabled"] is True,
            daily_cap_minutes=_count(data, "daily_cap_minutes"),
            explorer_at=_count(data, "explorer_at"),
            level_up_days=_count(data, "level_up_days"),
            show_ahead_days=_count(data, "show_ahead_days"),
            anomaly_target_percent=_count(data, "anomaly_target_percent"),
            first_steps=tuple(data["first_steps"]),
            seasonal=tuple(data["seasonal"]),
            skills=tuple(data["skills"]),
            next_day_enabled=data.get("next_day_enabled") is True,
            next_day_per_day=_optional(data, "next_day_per_day"),
            next_day_keep_free_emails=_optional(data, "next_day_keep_free_emails"),
            next_day_gap_days=_optional(data, "next_day_gap_days"),
            next_day_after_days=_optional(data, "next_day_after_days"),
            milestones=_items(data, "milestones"),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning("data/quests.json cannot be read: quests stay off", exc_info=True)
        return Settings()
