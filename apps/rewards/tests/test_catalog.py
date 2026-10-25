"""The benefit tiers in data/rewards.json: flagged as a draft, on real fruit levels, in order, with a gentle curve that follows the founder plan."""

import json

import pytest

from apps.rewards import catalog

TIERS = catalog.all_tiers()


def test_the_file_opens_with_its_draft_flag_and_a_description():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    assert list(data)[:2] == ["_status", "_about"]
    assert data["_status"] == "DRAFT: founder to confirm"


def test_every_tier_sits_on_a_fruit_level_and_the_levels_rise():
    numbers = [tier.level.number for tier in TIERS]
    assert numbers == sorted(set(numbers)) and 1 <= numbers[0] and numbers[-1] <= 30


def test_the_first_tier_is_five_percent_at_the_first_level():
    assert TIERS[0].level.number == 1 and TIERS[0].level.hours == 8
    assert TIERS[0].discount == 5 and TIERS[0].gift_card is None


def test_discounts_rise_gently_and_stop_at_twenty_five_percent():
    discounts = [tier.discount for tier in TIERS]
    assert discounts == sorted(discounts) and discounts[-1] == 25
    assert all(
        later - earlier <= 3 for earlier, later in zip(discounts, discounts[1:], strict=False)
    )


def test_gift_cards_start_in_the_middle_levels_and_use_known_kinds_and_bands():
    gifted = [tier for tier in TIERS if tier.gift_card]
    assert gifted and min(tier.level.number for tier in gifted) >= 10
    assert all(tier.level.number >= 10 for tier in gifted if tier.gift_card)
    assert all(
        tier.gift_card.kind in catalog.GIFT_KINDS and tier.gift_card.size in catalog.GIFT_SIZES
        for tier in gifted
    )
    assert all(tier.gift_card for tier in TIERS if tier.level.number >= 12)


def test_the_file_holds_numbers_and_kinds_only():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    for item in data["tiers"]:
        assert set(item) <= {"level", "discount", "gift_card"}
        assert set(item.get("gift_card", {})) <= {"kind", "size"}


@pytest.mark.parametrize(
    "item",
    [
        {"level": 99, "discount": 5},
        {"level": 1, "discount": 5, "gift_card": {"kind": "cash", "size": "small"}},
        {"level": 1, "discount": 5, "gift_card": {"kind": "business", "size": "huge"}},
    ],
)
def test_a_tier_on_an_unknown_level_or_gift_card_is_refused(item):
    with pytest.raises(ValueError):
        catalog._tier(item)
