"""Launch gates: what a visitor is offered depends on what exists in their market, so no tab opens an empty page (slice L3; the numbers are the founder's draft in data/launch.json)."""

import json
import logging
import time
from dataclasses import dataclass
from functools import cache, cached_property
from pathlib import Path

from django.conf import settings

from apps.events import services as events
from apps.rewards import pledges

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "launch.json"
MARKETS = ("US", "IL")  # the two country versions of the site (docs/LAUNCH.md, D1)
# The owner, 2026-11-06: when nothing says where the visitor is, the site is the United States'.
DEFAULT_MARKET = "US"
# Set only after an explicit choice; the country switch that writes it is slice L5a.
MARKET_COOKIE = "bv_market"


@dataclass(frozen=True)
class Numbers:
    # Upcoming volunteer days a market needs before visitors see Explore and Calendar.
    explore_min_days: int
    # Pledged businesses a market needs before visitors see Perks.
    perks_min_businesses: int
    # Donate is shown to visitors only when the site really takes money.
    money_donations_open: bool


@cache
def numbers():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return Numbers(**{name: data[name] for name in Numbers.__dataclass_fields__})


_kept = {}  # (gate, market) -> (valid until, open?): what this server last read


def _is_open(gate, market, read):
    """Whether a gate is open. The answer is kept for LAUNCH_GATE_SECONDS, so a visitor's page does not wake the database; a gate that cannot be read stays closed (and is tried again) instead of taking a public page down."""
    now = time.monotonic()
    kept = _kept.get((gate, market))
    if kept and kept[0] > now:
        return kept[1]
    try:
        is_open = read()
    except Exception:
        logger.warning(
            "Launch gate %s could not be read for %s: closed", gate, market, exc_info=True
        )
        return False
    if settings.LAUNCH_GATE_SECONDS:
        _kept[(gate, market)] = (now + settings.LAUNCH_GATE_SECONDS, is_open)
    return is_open


def market_of(request):
    """The visitor's market: the one they chose and the browser remembered, otherwise the United States."""
    chosen = request.COOKIES.get(MARKET_COOKIE, "")
    return chosen if chosen in MARKETS else DEFAULT_MARKET


class Gates:
    """Which parts of the site a visitor is offered in this market. A count is read once, and only when asked for."""

    def __init__(self, market):
        self.market = market

    @cached_property
    def days(self):
        """Explore and Calendar: the market has enough upcoming volunteer days."""
        return _is_open(
            "days",
            self.market,
            lambda: events.upcoming_count(self.market) >= numbers().explore_min_days,
        )

    @cached_property
    def pledges(self):
        """Perks: the market has a business that took the pledge."""
        return _is_open(
            "pledges",
            self.market,
            lambda: pledges.live_count(self.market) >= numbers().perks_min_businesses,
        )

    @property
    def money(self):
        """Donate for visitors: money donations work."""
        return numbers().money_donations_open


def gates_for(request):
    """The gates of this request's market, made once so the menus, the footer and the page share the same counts."""
    if not hasattr(request, "_bv_gates"):
        request._bv_gates = Gates(market_of(request))
    return request._bv_gates
