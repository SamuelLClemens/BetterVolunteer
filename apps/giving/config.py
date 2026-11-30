"""The giving switches and numbers, read once from data/giving.json (DRAFT; legal items 560, 561, 574, 575 and 587 to 589). A file that cannot be read keeps every feature off."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "giving.json"


@dataclass(frozen=True)
class Settings:
    pledges_enabled: bool = (
        False  # a business drafts pledges, staff approve, the page shows them (items 560, 561)
    )
    max_units: int = 500  # the most units one pledge may state (owner question 580)
    max_open_pledges: int = 20  # pledges one business may keep drafted, waiting or approved
    donation_pay_enabled: bool = (
        False  # BZ8b scaffold: Apple Pay and Google Pay donations (items 587 to 589)
    )
    donation_min_minor: int = 100  # the smallest gift, in cents or agorot (DRAFT)
    donation_max_minor: int = (
        100_000  # the largest gift through the site, in cents or agorot (DRAFT)
    )


def _whole(value, key):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{key} must be a whole number of 1 or more")
    return value


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            pledges_enabled=data["pledges_enabled"] is True,
            max_units=_whole(data["max_units"], "max_units"),
            max_open_pledges=_whole(data["max_open_pledges"], "max_open_pledges"),
            donation_pay_enabled=data["donation_pay_enabled"] is True,
            donation_min_minor=_whole(data["donation_min_minor"], "donation_min_minor"),
            donation_max_minor=_whole(data["donation_max_minor"], "donation_max_minor"),
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        logger.warning("data/giving.json cannot be read, giving pledges stay off: %s", error)
        return Settings()


def enabled():
    return settings().pledges_enabled


def pay_switch():
    """The BZ8b switch alone; the whole gate (this, the launch gate, Donate and a wallet provider) is `pay.is_open`."""
    return settings().donation_pay_enabled
