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
    nycparks_enabled: bool = False
    partner_il_enabled: bool = (
        False  # OF3: the Israel partner slot; also needs a PERMITTED verdict and an address
    )
    partner_il_url: str = (
        ""  # the partner's feed address named in the written agreement; empty means nothing is read
    )
    provider_refresh_hours: int = 156  # a public-data source is read about once a week (6.5 days, so a daily run lands on day 7)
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
    from .providers import get  # noqa: PLC0415

    provider = get(name)
    if provider is not None and provider.verdict != "PERMITTED":
        return False  # OF1: a source whose terms are PARTNER, COUNSEL or NO never runs, whatever the file says
    return bool(getattr(settings(), f"{name}_enabled", False))


def providers_on():
    """The public-data sources this deploy fetches: those whose switch is on and whose market the deploy serves. A one-country deploy (BV_COUNTRY) never fetches the other country's sources; a deploy serving both markets fetches all."""
    from apps.core import markets  # noqa: PLC0415  (apps.core.markets imports apps.orgs; a module-level import would couple config to the models)

    from .providers import PROVIDERS  # noqa: PLC0415

    instance = markets.instance()
    return [
        name
        for name, p in PROVIDERS.items()
        if provider_on(name) and (not instance or p.market == instance)
    ]


def anything_on():
    return enabled() or bool(providers_on())
