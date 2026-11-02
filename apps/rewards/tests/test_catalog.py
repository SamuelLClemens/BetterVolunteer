"""The rewards in data/rewards.json: flagged as a draft, a flat base discount, and one tier for each of the 20 fruit levels (a kind, a size band and pool access that never shrinks as the level rises), with no amounts and no value per hour."""

import json

import pytest

from apps.levels import ladder
from apps.rewards import catalog

TIERS = catalog.all_tiers()
SIZE_ORDER = {size: place for place, size in enumerate(catalog.SIZES)}
ALLOWED_KEYS = {"level", "kind", "size", "source", "early_hours", "monthly_claims"}


def test_the_file_opens_with_its_draft_flag_and_a_description():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    assert list(data)[:2] == ["_status", "_about"]
    assert data["_status"] == "DRAFT: founder to confirm"


def test_the_base_discount_is_a_flat_five_percent():
    assert catalog.base().discount == 5
    assert str(catalog.base().discount_text) == "<bdi>5%</bdi>"


def test_no_tier_carries_a_percent_an_amount_or_a_value_per_hour():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    assert set(data["base"]) == {"discount"}
    for item in data["tiers"]:
        assert set(item) <= ALLOWED_KEYS  # kinds, bands and numbers of hours or claims only


def test_every_fruit_level_has_exactly_one_tier():
    numbers = [tier.level.number for tier in TIERS]
    assert numbers == [level.number for level in ladder.all_levels()] == list(range(1, 21))


def test_the_first_tier_is_the_first_level_with_the_smallest_access():
    first = TIERS[0]
    assert first.level.number == 1 and first.level.hours == 8
    assert (first.kind, first.size, first.source) == ("discount", "small", "")
    assert (first.early_hours, first.monthly_claims) == (0, 1)


def test_pool_access_only_grows_with_the_level():
    for earlier, later in zip(TIERS, TIERS[1:], strict=False):
        assert later.early_hours >= earlier.early_hours
        assert later.monthly_claims >= earlier.monthly_claims
    assert TIERS[-1].monthly_claims > TIERS[0].monthly_claims


def test_the_size_band_of_one_kind_never_shrinks():
    for kind in catalog.KINDS:
        sizes = [SIZE_ORDER[tier.size] for tier in TIERS if tier.kind == kind]
        assert sizes and sizes == sorted(sizes)


def test_every_kind_appears_and_gift_cards_come_last_in_the_order_of_forms():
    first_seen = {
        kind: min(t.level.number for t in TIERS if t.kind == kind) for kind in catalog.KINDS
    }
    assert set(first_seen) == set(catalog.KINDS)
    others = [first_seen[kind] for kind in catalog.KINDS if kind != "gift_card"]
    assert (
        max(others) < first_seen["gift_card"]
    )  # a discount, goods and services before any gift card
    assert first_seen["discount"] == 1


def test_only_gift_cards_have_a_source():
    for tier in TIERS:
        assert (tier.kind == "gift_card") == (tier.source in catalog.GIFT_SOURCES)


GOOD = {"level": 1, "kind": "discount", "size": "small", "early_hours": 0, "monthly_claims": 1}


@pytest.mark.parametrize(
    "change",
    [
        {"level": 99},
        {"kind": "cash"},
        {"size": "huge"},
        {"early_hours": -1},
        {"monthly_claims": 0},
        {"source": "business"},  # a source on something that is not a gift card
        {"kind": "gift_card"},  # a gift card with no source
        {"kind": "gift_card", "source": "bank"},
    ],
)
def test_a_tier_with_an_unknown_value_is_refused(change):
    with pytest.raises(ValueError):
        catalog._tier({**GOOD, **change})


def test_a_missing_or_repeated_level_is_refused(monkeypatch):
    items = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))["tiers"]
    monkeypatch.setattr(catalog, "_data", lambda: {"tiers": items[:-1]})
    with pytest.raises(ValueError):
        catalog.all_tiers.__wrapped__()
    monkeypatch.setattr(catalog, "_data", lambda: {"tiers": [*items, items[0]]})
    with pytest.raises(ValueError):
        catalog.all_tiers.__wrapped__()
