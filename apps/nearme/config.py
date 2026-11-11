"""The switch and the limits of near-me search, read from data/nearme.json (DRAFT); a file that cannot be read means OFF."""

import json
import logging
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "nearme.json"


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    max_results: int = 30
    max_candidates: int = 300
    units: dict = field(
        default_factory=lambda: {
            "US": ("mi", (5, 10, 25, 50), 25),
            "IL": ("km", (5, 10, 25, 50), 25),
        }
    )


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            enabled=bool(data["enabled"]),
            max_results=max(1, min(int(data["max_results"]), 100)),
            max_candidates=max(1, min(int(data["max_candidates"]), 1000)),
            units={
                code: (row["unit"], tuple(int(v) for v in row["values"]), int(row["default"]))
                for code, row in data["radius"].items()
            },
        )
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        logger.warning("data/nearme.json cannot be read: near-me stays off", exc_info=True)
        return Settings()


def enabled():
    """True when the owner's switch is on."""
    return settings().enabled
