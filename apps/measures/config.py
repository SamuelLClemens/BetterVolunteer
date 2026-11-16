"""The switch and the DRAFT targets of the staff measures page, read from data/measures.json; a file that cannot be read means OFF and no targets."""

import json
import logging
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "measures.json"


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    targets: dict = field(default_factory=dict)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            enabled=data["enabled"] is True,
            targets={key: int(value) for key, value in data["targets"].items()},
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning(
            "data/measures.json cannot be read: the measures page stays off", exc_info=True
        )
        return Settings()


def enabled():
    """True only when the owner's switch is on."""
    return settings().enabled


def target(key):
    """The DRAFT target the file gives for one measure, or None when it gives none."""
    return settings().targets.get(key)
