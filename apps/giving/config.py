"""The giving pledges switch and numbers, read once from data/giving.json (DRAFT; legal items 560, 561, 574 and 575). A file that cannot be read keeps the feature off."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "giving.json"


@dataclass(frozen=True)
class Settings:
    pledges_enabled: bool = (
        False  # a business drafts pledges, staff approve, the page shows them (items 560, 561)
    )
    max_units: int = 500  # the most units one pledge may state (owner question 580)
    max_open_pledges: int = 20  # pledges one business may keep drafted, waiting or approved


def _whole(value, key):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{key} must be a whole number of 1 or more")
    return value


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            pledges_enabled=data["pledges_enabled"] is True,
            max_units=_whole(data["max_units"], "max_units"),
            max_open_pledges=_whole(data["max_open_pledges"], "max_open_pledges"),
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        logger.warning("data/giving.json cannot be read, giving pledges stay off: %s", error)
        return Settings()


def enabled():
    return settings().pledges_enabled
