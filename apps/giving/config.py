"""The giving switches and numbers, read once from data/giving.json (DRAFT; legal items 560, 561, 570 to 575, 587 to 589, 621 and 622). A file that cannot be read keeps every feature off."""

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
    grants_enabled: bool = (
        False  # BZ5: an approved item or service pledge becomes an open offer (items 562, 573, 575)
    )
    discount_totals_enabled: bool = False  # BZ7: a discount total shows its terms, "recorded so far" and Open or Fully used (items 565, 578)
    donation_pledges_enabled: bool = False  # BZ8a: a donation pledge records once or yearly, staff mark it received outside (items 566, 579)
    gift_amounts_enabled: bool = False  # BZ6: a gift card pledge becomes a paced offer of cards; needs a cash cap (items 563, 564, 580, 582)
    grant_days: int = 90  # how long a pledge with no last day stays open (DRAFT)
    grant_use_by_days: int = 30  # days a claimed unit may be used after the offer ends (DRAFT)
    max_units: int = 500  # the most units one pledge may state (owner question 580)
    max_open_pledges: int = 20  # pledges one business may keep drafted, waiting or approved
    donation_pay_enabled: bool = (
        False  # BZ8b scaffold: Apple Pay and Google Pay donations (items 587 to 589)
    )
    donation_min_minor: int = 100  # the smallest gift, in cents or agorot (DRAFT)
    donation_max_minor: int = (
        100_000  # the largest gift through the site, in cents or agorot (DRAFT)
    )
    winners_enabled: bool = (
        False  # BZ9: one prize drawn among members who opt in (items 570 to 572, 581, 621, 622)
    )
    draw_accept_days: int = (
        7  # days a drawn member has to accept before the prize passes on (DRAFT)
    )
    draw_rounds: int = (
        3  # the most times one prize is drawn: the first draw and the second draws (DRAFT)
    )
    draw_min_days: int = 7  # the shortest entry window a draw may have (DRAFT)
    draw_keep_days: int = (
        30  # days after the close that the entry list is kept, then deleted (DRAFT)
    )


def _whole(value, key):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{key} must be a whole number of 1 or more")
    return value


def _draw_numbers(data):
    """BZ9: the switch and its DRAFT numbers. The entry list is kept past the last possible second draw, so a second draw always has it."""
    found = {
        "winners_enabled": data["winners_enabled"] is True,
        "draw_accept_days": _whole(data["draw_accept_days"], "draw_accept_days"),
        "draw_rounds": _whole(data["draw_rounds"], "draw_rounds"),
        "draw_min_days": _whole(data["draw_min_days"], "draw_min_days"),
        "draw_keep_days": _whole(data["draw_keep_days"], "draw_keep_days"),
    }
    if found["draw_keep_days"] <= found["draw_accept_days"] * found["draw_rounds"]:
        raise ValueError("draw_keep_days must outlast every second draw")
    return found


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            pledges_enabled=data["pledges_enabled"] is True,
            grants_enabled=data["grants_enabled"] is True,
            discount_totals_enabled=data["discount_totals_enabled"] is True,
            donation_pledges_enabled=data["donation_pledges_enabled"] is True,
            gift_amounts_enabled=data["gift_amounts_enabled"] is True,
            grant_days=_whole(data["grant_days"], "grant_days"),
            grant_use_by_days=_whole(data["grant_use_by_days"], "grant_use_by_days"),
            max_units=_whole(data["max_units"], "max_units"),
            max_open_pledges=_whole(data["max_open_pledges"], "max_open_pledges"),
            donation_pay_enabled=data["donation_pay_enabled"] is True,
            donation_min_minor=_whole(data["donation_min_minor"], "donation_min_minor"),
            donation_max_minor=_whole(data["donation_max_minor"], "donation_max_minor"),
            **_draw_numbers(data),
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        logger.warning("data/giving.json cannot be read, giving pledges stay off: %s", error)
        return Settings()


def enabled():
    return settings().pledges_enabled


def grants_enabled():
    """BZ5 needs the pledge switch too: with either off, no offer is made and no page exists."""
    return settings().pledges_enabled and settings().grants_enabled


def discount_enabled():
    """BZ7 needs the pledge switch too: with either off, a discount total shows only the words as before."""
    return settings().pledges_enabled and settings().discount_totals_enabled


def gift_enabled():
    """BZ6 needs the pledge switch too. Even then no card reaches a member until the owner sets `cash_yearly_cap` for the currency (benefits config)."""
    return settings().pledges_enabled and settings().gift_amounts_enabled


def donation_pledges_enabled():
    """BZ8a needs the pledge switch too. It moves no money and never opens the payment gate (`pay.is_open`)."""
    return settings().pledges_enabled and settings().donation_pledges_enabled


def pay_switch():
    """The BZ8b switch alone; the whole gate (this, the launch gate, Donate and a wallet provider) is `pay.is_open`."""
    return settings().donation_pay_enabled


def winners_enabled():
    """BZ9 needs the pledge switch too; a draw of an item or service also needs BZ5's switch and one of gift cards BZ6's (`draw_kind_open`)."""
    return settings().pledges_enabled and settings().winners_enabled


def draw_kind_open(kind):
    """True when a prize of this kind may be drawn now: the draw switch and the switch of the kind awarded."""
    if not winners_enabled():
        return False
    return (
        gift_enabled() if kind == "gift_card" else kind in ("item", "service") and grants_enabled()
    )
