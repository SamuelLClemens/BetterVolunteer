"""The benefit engine's switches and numbers, read once from data/benefits.json (DRAFT); a file that cannot be read keeps the engine and the Community Pool off and allows no cash equivalent."""

import json
import logging
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "benefits.json"
CURRENCIES = ("USD", "ILS")  # the two launch countries' currencies (apps/rewards/scan.py CURRENCY)


@dataclass(frozen=True)
class Settings:
    enabled: bool = False  # releases, holds, claims and the For you lists
    hold_hours: int = 72  # a held unit waits this long for Claim, then returns to the pool
    recent_days: int = 90  # the ranking's window for benefits received and hours volunteered
    max_units: int = 100000  # the most units one offer may list
    max_days: int = 366  # the longest an offer may run
    cash_kinds: tuple = ("gift_card",)  # cash equivalents: hidden in benefits-safe mode, capped
    cash_yearly_cap: dict = field(
        default_factory=dict
    )  # currency: Decimal, or None for no cash equivalent at all
    pool_enabled: bool = False  # donating a unit, the Community Pool and referral nominations (G6)
    offer_days: int = 30  # a nomination waits this long for the member's answer
    nomination_days: int = 183  # an accepted nomination lasts about six months
    open_limit: int = 50  # the most unanswered nominations one partner may have at once
    vouchers_enabled: bool = (
        False  # the voucher page with its code and the cashier's redeem page (D3)
    )

    def cash_cap(self, currency):
        """The most cash-equivalent value a member may receive in one calendar year, or None (none at all)."""
        return self.cash_yearly_cap.get(currency)


def _count(data, key):
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{key} must be a whole number of 1 or more")
    return value


def _caps(data):
    caps = {}
    for currency in CURRENCIES:
        raw = data["cash_yearly_cap"][currency]
        if raw is None:
            caps[currency] = None
            continue
        if isinstance(raw, bool) or not isinstance(raw, int | float | str):
            raise ValueError(f"cash_yearly_cap.{currency} must be a number or null")
        amount = Decimal(str(raw))
        if amount < 0:
            raise ValueError(f"cash_yearly_cap.{currency} must not be negative")
        caps[currency] = amount
    return caps


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        kinds = data["cash_kinds"]
        if not isinstance(kinds, list) or not all(isinstance(k, str) for k in kinds):
            raise ValueError("cash_kinds must be a list of kinds")
        return Settings(
            enabled=data["enabled"] is True,
            hold_hours=_count(data, "hold_hours"),
            recent_days=_count(data, "recent_days"),
            max_units=_count(data, "max_units"),
            max_days=_count(data, "max_days"),
            cash_kinds=tuple(kinds),
            cash_yearly_cap=_caps(data),
            pool_enabled=data["pool_enabled"] is True,
            offer_days=_count(data, "offer_days"),
            nomination_days=_count(data, "nomination_days"),
            open_limit=_count(data, "open_limit"),
            vouchers_enabled=data["vouchers_enabled"] is True,
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError, InvalidOperation):
        logger.warning(
            "data/benefits.json cannot be read: the benefit engine stays off", exc_info=True
        )
        return Settings()


def enabled():
    return settings().enabled


def pool_enabled():
    """True while donating and the Community Pool are on: they need the whole engine on as well."""
    return settings().enabled and settings().pool_enabled


def vouchers_enabled():
    """True while the voucher page and the redeem page are on. It does not need the engine: a unit claimed earlier stays usable even if the engine is switched off."""
    return settings().vouchers_enabled
