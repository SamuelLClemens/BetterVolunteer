"""The switch and cache time of the Impact and Donate page (DN1), read from data/impact.json; a file that cannot be read means no Donate button and the default cache. The file holds no value of an hour: none is ever shown (owner's ruling of 2026-11-30; legal item 554)."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "impact.json"
DEFAULT_CACHE_SECONDS = 600


@dataclass(frozen=True)
class Settings:
    donate_enabled: bool = False
    donate_url: str = ""
    cache_seconds: int = DEFAULT_CACHE_SECONDS


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            donate_enabled=data["donate_enabled"] is True,
            donate_url=str(data["donate_url"]).strip(),
            cache_seconds=max(0, int(data["cache_seconds"])),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning("data/impact.json cannot be read: no Donate button", exc_info=True)
        return Settings()


def donate_open():
    """True only when the switch is on and the payment page's address is an https one."""
    found = settings()
    return found.donate_enabled and found.donate_url.startswith("https://")
