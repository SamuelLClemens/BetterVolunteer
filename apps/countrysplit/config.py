"""The split's switch and numbers, read from data/countrysplit.json (DRAFT); a file that cannot be read means OFF, so a broken file never redirects anyone."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "countrysplit.json"


@dataclass(frozen=True)
class Settings:
    redirects_enabled: bool = False
    country: str = "IL"
    target_host: str = ""
    hold_days: int = 30
    record_max_age_days: int = 2
    source_bucket: str = ""
    target_bucket: str = ""


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        host = str(data["target_host"]).strip().lower()
        if not host or "/" in host or " " in host:
            raise ValueError("target_host")
        return Settings(
            redirects_enabled=data["redirects_enabled"] is True,
            country=str(data["country"]).upper(),
            target_host=host,
            hold_days=max(0, int(data["hold_days"])),
            record_max_age_days=max(1, int(data["record_max_age_days"])),
            source_bucket=str(data["buckets"]["source"]),
            target_bucket=str(data["buckets"]["target"]),
        )
    except (OSError, ValueError, KeyError, TypeError):
        logger.warning("data/countrysplit.json is missing or malformed: redirects are off")
        return Settings()


def redirects_on():
    """True only while the file says so and names a host (the switch of docs/OPS.md, Country split)."""
    current = settings()
    return current.redirects_enabled and bool(current.target_host)
