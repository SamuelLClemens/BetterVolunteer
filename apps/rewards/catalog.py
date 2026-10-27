"""What a member gets, read once from data/rewards.json: a flat base discount for every Active member, and tiers of level-weighted pool access (apps.levels). Numbers and kinds only; the words are built and translated in the templates."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils.html import format_html

from apps.levels.ladder import Level, get

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "rewards.json"
GIFT_KINDS = ("business", "shared")  # from one participating business; funded by several together
SIZES = (
    "small",
    "medium",
    "large",
)  # size bands in words (offers and gift cards): amounts wait for D1 and D3


@dataclass(frozen=True)
class GiftCard:
    kind: str  # one of GIFT_KINDS
    size: str  # one of SIZES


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
    level: Level  # the fruit level that unlocks this tier
    early_hours: int  # hours before other members that this level may claim from the pool
    offer_size: str  # the largest pool offer this level reaches, one of SIZES
    monthly_claims: int  # the most pool claims a month
    gift_card: GiftCard | None

    @property
    def early_minutes(self):
        return self.early_hours * 60


def _tier(item):
    level = get(item["level"])
    if level is None:
        raise ValueError(f"data/rewards.json: level {item['level']} is not one of the fruit levels")
    if item["offer_size"] not in SIZES:
        raise ValueError(
            f"data/rewards.json: unknown offer size {item['offer_size']} at level {level.number}"
        )
    if item["early_hours"] < 0 or item["monthly_claims"] < 1:
        raise ValueError(
            f"data/rewards.json: level {level.number} needs early_hours of 0 or more and monthly_claims of 1 or more"
        )
    gift = item.get("gift_card")
    if gift and (gift["kind"] not in GIFT_KINDS or gift["size"] not in SIZES):
        raise ValueError(f"data/rewards.json: unknown gift card {gift} at level {level.number}")
    return Tier(
        level,
        item["early_hours"],
        item["offer_size"],
        item["monthly_claims"],
        GiftCard(gift["kind"], gift["size"]) if gift else None,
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
    """The pool access tiers, lowest level first."""
    return tuple(sorted((_tier(item) for item in _data()["tiers"]), key=lambda t: t.level.number))
