"""The business page's switches, tier rules and growth window, read once from data/business_page.json (DRAFT; legal items 163 to 168). A file that cannot be read keeps every part off and sets no tier."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "business_page.json"
KNOWN_TIERS = ("supporter", "partner", "champion")  # lowest first; the words are in tiers.LABELS
FLOOR = 10  # a rule counts members as 0 (no need) or at least this many: no count under 10 decides a label (G9's floor)


@dataclass(frozen=True)
class Rule:
    """What a business must reach to hold one tier: months of a live pledge, different members who used the discount, approved offers."""

    id: str
    months: int
    people: int
    offers: int


@dataclass(frozen=True)
class Settings:
    images_enabled: bool = False  # the logo and the banner show (item 163)
    contact_enabled: bool = False  # the public email and phone show (item 164)
    directory_enabled: bool = False  # /give-back/ exists (item 165)
    tiers_enabled: bool = False  # the Supporter, Partner and Champion label shows (item 166)
    sticker_enabled: bool = False  # the team may print the window sticker (item 167)
    growth_enabled: bool = (
        False  # the team sees its growth numbers on the page and may download them (item 168)
    )
    growth_window_days: int = 90  # how far back the growth numbers look
    directory_limit: int = 60  # businesses one metro lists before "and more"
    tiers: tuple = ()  # Rule, lowest first


def _whole(value, key, low=0, high=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise ValueError(f"{key} must be a whole number of {low} or more")
    if high is not None and value > high:
        raise ValueError(f"{key} must be at most {high}")
    return value


def _rules(rows):
    """The tier rules, checked: known ids in order, each at least as hard as the one before, members never between 1 and 9."""
    rules = []
    for row in rows:
        people = _whole(row["people"], "people")
        if 0 < people < FLOOR:
            raise ValueError(f"people must be 0 or at least {FLOOR}")
        rules.append(
            Rule(
                str(row["id"]),
                _whole(row["months"], "months"),
                people,
                _whole(row["offers"], "offers"),
            )
        )
    ids = [rule.id for rule in rules]
    if ids != [name for name in KNOWN_TIERS if name in ids]:
        raise ValueError("tiers must name supporter, partner and champion once each, lowest first")
    for low, high in zip(rules, rules[1:], strict=False):
        if any(getattr(high, f) < getattr(low, f) for f in ("months", "people", "offers")):
            raise ValueError("a higher tier must ask for at least as much as the one below it")
    return tuple(rules)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            images_enabled=data["images_enabled"] is True,
            contact_enabled=data["contact_enabled"] is True,
            directory_enabled=data["directory_enabled"] is True,
            tiers_enabled=data["tiers_enabled"] is True,
            sticker_enabled=data["sticker_enabled"] is True,
            growth_enabled=data["growth_enabled"] is True,
            growth_window_days=_whole(data["growth_window_days"], "growth_window_days", 1, 730),
            directory_limit=_whole(data["directory_limit"], "directory_limit", 1),
            tiers=_rules(data["tiers"]),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning(
            "data/business_page.json cannot be read: the business page extras stay off",
            exc_info=True,
        )
        return Settings()
