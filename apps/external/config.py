"""The switch and the limits of the calendar feeds, read from data/external_feeds.json (DRAFT); a file that cannot be read means OFF."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "external_feeds.json"


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    nps_enabled: bool = False
    max_bytes: int = 1_000_000
    timeout_seconds: int = 10
    max_redirects: int = 3
    max_events: int = 2000
    max_active_days: int = 200
    max_instances_per_event: int = 60
    horizon_days: int = 180
    refresh_hours: int = 20
    manual_refresh_minutes: int = 15
    add_tries_per_hour: int = 5
    delete_after_days: int = 30
    shown_per_page: int = 50


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(**{k: data[k] for k in Settings.__dataclass_fields__ if k in data})
    except (OSError, ValueError, TypeError):
        logger.warning("data/external_feeds.json cannot be read: feeds stay off", exc_info=True)
        return Settings()


def enabled():
    """True when the owner's switch is on (a pull request edits the file; legal items 45, 47, 49)."""
    return settings().enabled


def provider_on(name):
    """True when a public-data source (a provider with its own switch in the file) is on."""
    return bool(getattr(settings(), f"{name}_enabled", False))


def providers_on():
    """The public-data sources this deploy fetches. The Israeli deploy (BV_COUNTRY=IL) never fetches the United States National Park Service; a deploy serving the United States, or both markets, does as before."""
    from apps.core import markets  # noqa: PLC0415  (apps.core.markets imports apps.orgs; a module-level import would couple config to the models)

    if markets.instance() == "IL":
        return []
    return [name for name in ("nps",) if provider_on(name)]


def anything_on():
    return enabled() or bool(providers_on())
