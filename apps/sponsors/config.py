"""The revenue switches, read from data/revenue.json (DRAFT, all OFF); a file that cannot be read means OFF."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "revenue.json"


@dataclass(frozen=True)
class Switches:
    ads_enabled: bool = (
        False  # Sponsored slots on the landing page, the calendar list and nonprofit pages
    )
    adfree_enabled: bool = False  # the ad-free membership page and its link
    sponsored_days_enabled: bool = False  # a sponsored volunteer day names its sponsor (item 169)
    sponsored_quests_enabled: bool = False  # a sponsored quest names its sponsor (item 170)
    sponsored_goals_enabled: bool = False  # a metro's thermometer names its sponsor (item 231)


@cache
def switches():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Switches(
            ads_enabled=data["ads_enabled"] is True,
            adfree_enabled=data["adfree_enabled"] is True,
            sponsored_days_enabled=data["sponsored_days_enabled"] is True,
            sponsored_quests_enabled=data["sponsored_quests_enabled"] is True,
            sponsored_goals_enabled=data.get("sponsored_goals_enabled") is True,
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/revenue.json cannot be read: revenue stays off", exc_info=True)
        return Switches()
