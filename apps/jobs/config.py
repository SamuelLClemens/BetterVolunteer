"""The switch and the limits of job openings, read from data/jobs.json (DRAFT); a file that cannot be read means OFF."""

import json
import logging
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from apps.core import country

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "jobs.json"


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    structured_data: bool = False
    max_active_per_org: int = 10
    default_days: int = 60
    max_days: int = 180
    max_results: int = 50
    max_scan: int = 500
    reports_per_day: int = 10
    units: dict = field(
        default_factory=country.units
    )  # {country: (unit, radii, default)}: data/countries/<cc>/country.json
    reasons: tuple = (("other", "Something else"),)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            enabled=bool(data["enabled"]),
            structured_data=bool(data.get("structured_data", False)),
            max_active_per_org=max(1, min(int(data["max_active_per_org"]), 100)),
            default_days=max(1, int(data["default_days"])),
            max_days=max(1, min(int(data["max_days"]), 366)),
            max_results=max(1, min(int(data["max_results"]), 200)),
            max_scan=max(1, min(int(data["max_scan"]), 2000)),
            reports_per_day=max(1, int(data["reports_per_day"])),
            reasons=tuple((row["code"], row["label"]) for row in data["reasons"]),
        )
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        logger.warning("data/jobs.json cannot be read: jobs stay off", exc_info=True)
        return Settings()


def enabled():
    """True when the owner's switch is on."""
    return settings().enabled
