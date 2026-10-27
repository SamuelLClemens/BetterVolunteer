"""The rewards in data/rewards.json: flagged as a draft, a flat base discount, and tiers of level-weighted pool access on real fruit levels that never shrink as the level rises."""

import json

import pytest

from apps.rewards import catalog

TIERS = catalog.all_tiers()
SIZE_ORDER = {size: place for place, size in enumerate(catalog.SIZES)}


def test_the_file_opens_with_its_draft_flag_and_a_description():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    assert list(data)[:2] == ["_status", "_about"]
    assert data["_status"] == "DRAFT: founder to confirm"


def test_the_base_discount_is_a_flat_five_percent():
    assert catalog.base().discount == 5
    assert str(catalog.base().discount_text) == "<bdi>5%</bdi>"


def test_no_tier_carries_a_discount_so_the_level_never_changes_the_base():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    assert set(data["base"]) == {"discount"}
    for item in data["tiers"]:
        assert "discount" not in item
        assert set(item) <= {"level", "early_hours", "offer_size", "monthly_claims", "gift_card"}
        assert set(item.get("gift_card", {})) <= {"kind", "size"}


def test_every_tier_sits_on_a_fruit_level_and_the_levels_rise():
    numbers = [tier.level.number for tier in TIERS]
    assert numbers == sorted(set(numbers)) and 1 <= numbers[0] and numbers[-1] <= 30


def test_the_first_tier_is_the_first_level_with_the_smallest_access():
    first = TIERS[0]
    assert first.level.number == 1 and first.level.hours == 8
    assert (first.early_hours, first.offer_size, first.monthly_claims) == (0, "small", 1)
    assert first.gift_card is None


def test_access_only_grows_with_the_level():
    for earlier, later in zip(TIERS, TIERS[1:], strict=False):
        assert later.early_hours >= earlier.early_hours
        assert later.monthly_claims >= earlier.monthly_claims
        assert SIZE_ORDER[later.offer_size] >= SIZE_ORDER[earlier.offer_size]
    assert TIERS[-1].monthly_claims > TIERS[0].monthly_claims


def test_gift_cards_start_in_the_middle_levels_and_use_known_kinds_and_bands():
    gifted = [tier for tier in TIERS if tier.gift_card]
    assert gifted and min(tier.level.number for tier in gifted) >= 10
    assert all(tier.gift_card for tier in TIERS if tier.level.number >= 12)
    assert all(
        tier.gift_card.kind in catalog.GIFT_KINDS and tier.gift_card.size in catalog.SIZES
        for tier in gifted
    )


@pytest.mark.parametrize(
    "item",
    [
        {"level": 99, "early_hours": 0, "offer_size": "small", "monthly_claims": 1},
        {"level": 1, "early_hours": 0, "offer_size": "huge", "monthly_claims": 1},
        {"level": 1, "early_hours": -1, "offer_size": "small", "monthly_claims": 1},
        {"level": 1, "early_hours": 0, "offer_size": "small", "monthly_claims": 0},
        {
            "level": 1,
            "early_hours": 0,
            "offer_size": "small",
            "monthly_claims": 1,
            "gift_card": {"kind": "cash", "size": "small"},
        },
        {
            "level": 1,
            "early_hours": 0,
            "offer_size": "small",
            "monthly_claims": 1,
            "gift_card": {"kind": "business", "size": "huge"},
        },
    ],
)
def test_a_tier_on_an_unknown_level_size_or_gift_card_is_refused(item):
    with pytest.raises(ValueError):
        catalog._tier(item)
