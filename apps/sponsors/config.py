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


@cache
def switches():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Switches(
            ads_enabled=data["ads_enabled"] is True,
            adfree_enabled=data["adfree_enabled"] is True,
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/revenue.json cannot be read: revenue stays off", exc_info=True)
        return Switches()
