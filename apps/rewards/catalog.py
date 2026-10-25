"""The benefit tiers, read once from data/rewards.json: each tier unlocks at a fruit level (apps.levels) and carries numbers and kinds only; the words are built and translated in the templates."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils.html import format_html

from apps.levels.ladder import Level, get

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "rewards.json"
GIFT_KINDS = ("business", "shared")  # from one participating business; funded by several together
GIFT_SIZES = ("small", "medium", "large")  # size bands in words: the amounts wait for D1 and D3


@dataclass(frozen=True)
class GiftCard:
    kind: str  # one of GIFT_KINDS
    size: str  # one of GIFT_SIZES


@dataclass(frozen=True)
class Tier:
    level: Level  # the fruit level that unlocks this tier
    discount: int  # percent off at participating businesses
    gift_card: GiftCard | None

    @property
    def discount_text(self):
        """The percent as one unit (the sign is kept out of the translated sentence, and a right-to-left line cannot split it)."""
        return format_html("<bdi>{}%</bdi>", self.discount)


def _tier(item):
    level = get(item["level"])
    if level is None:
        raise ValueError(f"data/rewards.json: level {item['level']} is not one of the fruit levels")
    gift = item.get("gift_card")
    if gift and (gift["kind"] not in GIFT_KINDS or gift["size"] not in GIFT_SIZES):
        raise ValueError(f"data/rewards.json: unknown gift card {gift} at level {level.number}")
    return Tier(level, item["discount"], GiftCard(gift["kind"], gift["size"]) if gift else None)


@cache
def all_tiers():
    """The benefit tiers, lowest level first."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return tuple(sorted((_tier(item) for item in data["tiers"]), key=lambda t: t.level.number))
