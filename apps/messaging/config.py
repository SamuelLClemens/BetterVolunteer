"""The switch and the limits of messaging, read from data/messaging.json (DRAFT); a file that cannot be read means OFF."""

import json
import logging
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "messaging.json"
BODY_COLUMN = 4000  # the longest body the database holds, whatever the file says


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    messages_per_day: int = 20
    max_length: int = 2000
    reasons: dict = field(default_factory=lambda: {"other": "Something else"})


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            enabled=bool(data["enabled"]),
            messages_per_day=int(data["messages_per_day"]),
            max_length=min(int(data["max_length"]), BODY_COLUMN),
            reasons={row["code"]: row["label"] for row in data["reasons"]},
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/messaging.json cannot be read: messaging stays off", exc_info=True)
        return Settings()


def enabled():
    """True when the owner's switch is on."""
    return settings().enabled
