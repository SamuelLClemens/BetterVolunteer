"""The switches of the paper and card tools (slices P1 to P3), read from data/paper.json (DRAFT); a file that cannot be read gives every switch off."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "paper.json"


@dataclass(frozen=True)
class Settings:
    card_print_enabled: bool = False
    team_scan_enabled: bool = False
    assisted_enabled: bool = False


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            card_print_enabled=bool(data.get("card_print_enabled", False)),
            team_scan_enabled=bool(data.get("team_scan_enabled", False)),
            assisted_enabled=bool(data.get("assisted_enabled", False)),
        )
    except (OSError, ValueError, TypeError):
        logger.warning("data/paper.json cannot be read: every switch off", exc_info=True)
        return Settings()
