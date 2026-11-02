"""What a member gets, read once from data/rewards.json: a flat base discount for every Active member, and one benefit for each fruit level with its level-weighted pool access (apps.levels). Kinds, size bands and numbers only; the words are built and translated in the templates."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils.html import format_html

from apps.levels.ladder import Level, all_levels, get

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "rewards.json"
KINDS = (
    "discount",
    "merchandise_discount",
    "free_merchandise",
    "service",
    "gift_card",
)  # the order the guardrails set: a discount first, goods and services second, gift cards last
GIFT_SOURCES = ("business", "shared")  # from one participating business; funded by several together
SIZES = (
    "small",
    "medium",
    "large",
)  # size bands in words: amounts wait for D1 and D3


def _percent(value):
    """A percent as one unit (the sign is kept out of the translated sentence, and a right-to-left line cannot split it)."""
    return format_html("<bdi>{}%</bdi>", value)


@dataclass(frozen=True)
class Base:
    """The discount every Active member gets at every participating business, at every level."""

    discount: int  # percent

    @property
    def discount_text(self):
        return _percent(self.discount)


@dataclass(frozen=True)
class Tier:
    """The one benefit of a fruit level, and the pool access that comes with it."""

    level: Level  # the fruit level that unlocks this tier
    kind: str  # one of KINDS
    size: str  # one of SIZES
    source: str  # gift cards only, one of GIFT_SOURCES; "" for every other kind
    early_hours: int  # hours before other members that this level may claim from the pool
    monthly_claims: int  # the most pool claims a month

    @property
    def early_minutes(self):
        return self.early_hours * 60


def _tier(item):
    level = get(item["level"])
    if level is None:
        raise ValueError(f"data/rewards.json: level {item['level']} is not one of the fruit levels")
    if item["kind"] not in KINDS:
        raise ValueError(f"data/rewards.json: unknown kind {item['kind']} at level {level.number}")
    if item["size"] not in SIZES:
        raise ValueError(f"data/rewards.json: unknown size {item['size']} at level {level.number}")
    source = item.get("source", "")
    if (item["kind"] == "gift_card") != (source in GIFT_SOURCES):
        raise ValueError(
            f"data/rewards.json: level {level.number} needs a source on gift cards only"
        )
    if item["early_hours"] < 0 or item["monthly_claims"] < 1:
        raise ValueError(
            f"data/rewards.json: level {level.number} needs early_hours of 0 or more and monthly_claims of 1 or more"
        )
    return Tier(
        level, item["kind"], item["size"], source, item["early_hours"], item["monthly_claims"]
    )


@cache
def _data():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


@cache
def base():
    """The flat discount for Active members."""
    return Base(_data()["base"]["discount"])


@cache
def all_tiers():
    """One tier for each fruit level, lowest level first; a level that is missing or listed twice is refused."""
    tiers = tuple(sorted((_tier(item) for item in _data()["tiers"]), key=lambda t: t.level.number))
    if [tier.level.number for tier in tiers] != [level.number for level in all_levels()]:
        raise ValueError("data/rewards.json: every fruit level needs exactly one tier")
    return tiers
