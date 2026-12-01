"""Launch gates: what a visitor is offered depends on what exists in their market, so no tab opens an empty page (slice L3; the numbers are the founder's draft in data/launch.json)."""

import logging
import time
from dataclasses import dataclass
from functools import cache, cached_property

from django.conf import settings

from apps.events import observances
from apps.events import services as events
from apps.external import services as external
from apps.jobs import config as jobs_config
from apps.rewards import pledges

from . import data, markets

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Numbers:
    # Upcoming volunteer days a market needs before visitors see Explore and Calendar.
    explore_min_days: int
    # Pledged businesses a market needs before visitors see Perks.
    perks_min_businesses: int
    # Donate is shown to visitors only when the site really takes money.
    money_donations_open: bool
    # Days listed from organisations' own calendars (R1b) count toward the gate of Explore and Calendar, and nowhere else.
    external_days_count_toward_gate: bool
    # Metro gate (SU1): upcoming opportunities within `metro_window_days` days, from at least `metro_min_nonprofits` distinct nonprofits, make a launch metro ready for invitations.
    metro_min_opportunities: int
    metro_window_days: int
    metro_min_nonprofits: int


@cache
def numbers():
    values = data.load("launch")
    return Numbers(**{name: values[name] for name in Numbers.__dataclass_fields__})


@dataclass(frozen=True)
class MetroStatus:
    """Whether one launch metro may open invitations, and why not. It only says; nothing here changes a setting."""

    ready: bool
    reasons: tuple

    @property
    def label(self):
        return "ready" if self.ready else "not yet"


def metro_status(opportunities, nonprofits):
    """The metro gate: `opportunities` upcoming in the window from `nonprofits` distinct nonprofits against the numbers of data/launch.json. Counts of opportunities and nonprofits, never of people."""
    need = numbers()
    reasons = []
    if opportunities < need.metro_min_opportunities:
        reasons.append(f"{opportunities} of {need.metro_min_opportunities} opportunities")
    if nonprofits < need.metro_min_nonprofits:
        reasons.append(f"{nonprofits} of {need.metro_min_nonprofits} nonprofits")
    return MetroStatus(not reasons, tuple(reasons))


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
    """The visitor's market (slice L5a, apps/core/markets.py): their choice, else the browser's language, else the United States."""
    return markets.of(request)


class Gates:
    """Which parts of the site a visitor is offered in this market. A count is read once, and only when asked for."""

    def __init__(self, market):
        self.market = market

    def _days_in_market(self):
        """Posted days, plus (only while R1b is on and the setting says so) days listed from organisations' calendars. The L9 release rule and business numbers never add the second part."""
        total = events.upcoming_count(self.market)
        if numbers().external_days_count_toward_gate:
            total += external.count(self.market)
        return total

    @cached_property
    def days(self):
        """Explore and Calendar: the market has enough upcoming volunteer days."""
        return _is_open(
            "days",
            self.market,
            lambda: self._days_in_market() >= numbers().explore_min_days,
        )

    @property
    def calendar(self):
        """Calendar (package D): the market has observances in its own file (data/countries/<cc>/observances.json), so the month is never empty; otherwise the same rule as Explore. It reads no count while the file has entries."""
        return bool(observances.entries(self.market)) or self.days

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

    @property
    def jobs(self):
        """Jobs: the switch of job openings (data/jobs.json) is on, so no menu item leads to a 404. It reads no count."""
        return jobs_config.enabled()


def gates_for(request):
    """The gates of this request's market, made once so the menus, the footer and the page share the same counts."""
    if not hasattr(request, "_bv_gates"):
        request._bv_gates = Gates(market_of(request))
    return request._bv_gates
