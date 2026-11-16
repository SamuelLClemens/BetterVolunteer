"""The numbers and the switches of the volunteer lists, the widget and the demand insight, read from data/volunteers.json (DRAFT); a file that cannot be read gives the safe defaults (every switch off)."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "volunteers.json"
MIN_PEOPLE = 10  # a count of people under this is never shown, whatever the file says


@dataclass(frozen=True)
class Settings:
    notes_enabled: bool = False
    reliability_min_days: int = 3
    page_size: int = 50
    waiting_max: int = 50
    confirm_days_ahead: int = 2
    tags_max: int = 5
    tag_length: int = 20
    embed_enabled: bool = False
    demand_enabled: bool = False
    demand_min_people: int = MIN_PEOPLE


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            notes_enabled=bool(data["notes_enabled"]),
            reliability_min_days=max(1, int(data["reliability_min_days"])),
            page_size=max(10, int(data["page_size"])),
            waiting_max=max(1, int(data["waiting_max"])),
            confirm_days_ahead=max(2, int(data["confirm_days_ahead"])),
            tags_max=max(1, int(data["tags_max"])),
            tag_length=max(3, min(int(data["tag_length"]), 30)),
            embed_enabled=bool(data.get("embed_enabled", False)),
            demand_enabled=bool(data.get("demand_enabled", False)),
            demand_min_people=max(MIN_PEOPLE, int(data.get("demand_min_people", MIN_PEOPLE))),
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/volunteers.json cannot be read: defaults, notes off", exc_info=True)
        return Settings()
