"""The switch, rate and cache time of the Impact and Donate page (DN1), read from data/impact.json; a file that cannot be read means no Donate button, no value of time and the default cache."""

import json
import logging
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "impact.json"
DEFAULT_CACHE_SECONDS = 600
SYMBOLS = {
    "US": "$",
    "IL": "₪",
}  # each country's own currency: values are never added across countries


@dataclass(frozen=True)
class Settings:
    donate_enabled: bool = False
    donate_url: str = ""
    hourly_value: dict = field(default_factory=dict)  # country code to Decimal, or absent
    cache_seconds: int = DEFAULT_CACHE_SECONDS


def _rate(value):
    try:
        rate = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return rate if value is not None and rate > 0 else None


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        rates = {code: _rate(value) for code, value in data["hourly_value"].items()}
        return Settings(
            donate_enabled=data["donate_enabled"] is True,
            donate_url=str(data["donate_url"]).strip(),
            hourly_value={code: rate for code, rate in rates.items() if rate is not None},
            cache_seconds=max(0, int(data["cache_seconds"])),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning("data/impact.json cannot be read: no Donate button", exc_info=True)
        return Settings()


def donate_open():
    """True only when the switch is on and the payment page's address is an https one."""
    found = settings()
    return found.donate_enabled and found.donate_url.startswith("https://")


def rate(country):
    """The value of one volunteer hour in the country's currency, or None when the owner has not set one."""
    return settings().hourly_value.get(country)
