"""The switches and numbers of response accountability, read from data/responses.json (DRAFT); a file that cannot be read gives the safe defaults (the public badge off)."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "responses.json"
MIN_BADGE = 10  # the badge never shows from fewer answers than this, whatever the file says


@dataclass(frozen=True)
class Settings:
    inbox_enabled: bool = True
    nudge_enabled: bool = True
    nudge_after_days: int = 3
    window_days: int = 90
    team_min_responses: int = 3
    badge_enabled: bool = False
    badge_min_responses: int = MIN_BADGE
    badge_buckets: tuple = (24, 48, 72, 168)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        buckets = tuple(sorted({max(1, int(hours)) for hours in data["badge_buckets"]}))
        return Settings(
            inbox_enabled=bool(data["inbox_enabled"]),
            nudge_enabled=bool(data["nudge_enabled"]),
            nudge_after_days=max(1, int(data["nudge_after_days"])),
            window_days=max(7, int(data["window_days"])),
            team_min_responses=max(1, int(data["team_min_responses"])),
            badge_enabled=bool(data.get("badge_enabled", False)),
            badge_min_responses=max(MIN_BADGE, int(data.get("badge_min_responses", MIN_BADGE))),
            badge_buckets=buckets or Settings.badge_buckets,
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/responses.json cannot be read: defaults, badge off", exc_info=True)
        return Settings()
