"""The numbers and switches of the Find page, read once from data/find.json (DRAFT: founder to confirm); a file that cannot be read keeps the safe defaults (families and teens OFF)."""

import json
import logging
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parents[3] / "data" / "find.json"


@dataclass(frozen=True)
class Settings:
    page_size: int = 20
    max_pages: int = 10
    skills_min_share: float = 0.2
    weekend: dict = field(default_factory=lambda: {"US": (6, 7), "IL": (5, 6)})
    good_for: dict = field(
        default_factory=lambda: {
            "groups": True,
            "access": True,
            "families": False,
            "teens": False,
        }
    )
    saved_enabled: bool = True
    saved_per_member: int = 5
    digest_items: int = 5
    digests_per_day: int = 2


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        saved = data["saved"]
        return Settings(
            page_size=max(5, min(int(data["page_size"]), 50)),
            max_pages=max(1, min(int(data["max_pages"]), 50)),
            skills_min_share=max(0.0, min(float(data["skills_min_share"]), 1.0)),
            weekend={code: tuple(int(d) for d in days) for code, days in data["weekend"].items()},
            good_for={key: bool(value) for key, value in data["good_for"].items()},
            saved_enabled=bool(saved["enabled"]),
            saved_per_member=max(1, min(int(saved["max_per_member"]), 20)),
            digest_items=max(1, min(int(saved["digest_items"]), 20)),
            digests_per_day=max(1, min(int(saved["digests_per_member_per_day"]), 10)),
        )
    except (OSError, ValueError, TypeError, KeyError):
        logger.warning("data/find.json cannot be read: Find keeps its safe defaults", exc_info=True)
        return Settings()
