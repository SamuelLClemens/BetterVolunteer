"""data/plans.json is the founder's draft: marked DRAFT, the mock-up's four plans in order with prices empty, and bad edits are refused with a clear message."""

import json

import pytest
from django.utils import translation

from apps.sponsors import catalog


def test_the_file_is_marked_draft_and_says_what_it_is():
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    assert list(data)[:2] == ["_status", "_about"]
    assert data["_status"] == "DRAFT: founder to confirm"


def test_four_plans_in_order_with_the_mockups_values():
    rows = [
        (
            p.key,
            p.colour,
            p.stars,
            (p.discount.low, p.discount.high),
            p.gift_cards and (p.gift_cards.low, p.gift_cards.high),
            p.posts_per_month,
            p.free_backup,
        )
        for p in catalog.all_plans()
    ]
    assert rows == [
        ("starter", "slate", 1, (5, 20), None, 2, False),
        ("basic", "blue", 2, (5, 25), (1, 10_000), 5, True),
        ("pro", "green", 3, (5, 25), (1, 100_000), 10, True),
        ("ultimate", "orange", 4, (5, 25), (1, 1_000_000), 25, True),
    ]


def test_prices_are_empty_until_the_founder_sets_them():
    assert all(plan.price is None for plan in catalog.all_plans())


def test_the_launch_notice_is_on_in_the_draft():
    assert catalog.launch_notice() is True


def test_the_launch_notice_must_be_true_or_false(tmp_path, monkeypatch):
    data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
    data["launch_notice"] = "yes"
    path = tmp_path / "plans.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(catalog, "SOURCE", path)
    catalog.launch_notice.cache_clear()
    with pytest.raises(ValueError, match="launch_notice"):
        catalog.launch_notice()
    monkeypatch.undo()
    catalog.launch_notice.cache_clear()


def test_get_finds_a_plan_or_none():
    assert catalog.get("pro").name == "Pro"
    assert catalog.get("gold") is None and catalog.get("") is None


@pytest.mark.parametrize(
    "language, expected",
    [("en", "1,000,000"), ("he", "1,000,000"), ("de", "1.000.000"), ("ru", "1\xa0000\xa0000")],
)
def test_big_numbers_are_grouped_in_every_language(language, expected):
    with translation.override(language):
        assert str(catalog.grouped(1_000_000)) == f"<bdi>{expected}</bdi>"
        assert str(catalog.grouped(950)) == "<bdi>950</bdi>"


def test_star_drawing_numbers():
    pro = catalog.get("pro")
    assert pro.star_offsets == (0, 26, 52) and pro.star_width == 78


@pytest.fixture
def edited(tmp_path, monkeypatch):
    """Load the plans file after a change to its first plan."""

    def load(**changes):
        data = json.loads(catalog.SOURCE.read_text(encoding="utf-8"))
        data["plans"][0].update(changes)
        path = tmp_path / "plans.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        monkeypatch.setattr(catalog, "SOURCE", path)
        catalog.all_plans.cache_clear()
        return catalog.all_plans()

    yield load
    monkeypatch.undo()
    catalog.all_plans.cache_clear()


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"colour": "pink"}, "unknown colour"),
        ({"stars": 0}, "stars"),
        ({"stars": 6}, "stars"),
        ({"posts_per_month": -1}, "posts"),
        ({"discount": {"from": 30, "to": 20}}, "from <= to"),
        ({"discount": {"from": 5, "to": 150}}, "over 100"),
        ({"gift_cards": {"from": 1, "to": "10K"}}, "whole numbers"),
        ({"price": {"amount": 0, "currency": "USD", "period": "month"}}, "positive amount"),
        ({"price": {"amount": 10, "currency": "dollars", "period": "month"}}, "currency"),
        ({"price": {"amount": 10, "currency": "USD", "period": "week"}}, "period"),
        ({"key": "pro"}, "twice"),
    ],
)
def test_a_bad_edit_is_refused(edited, changes, message):
    with pytest.raises(ValueError, match=message):
        edited(**changes)


def test_a_good_price_is_read(edited):
    plans = edited(price={"amount": 90, "currency": "ILS", "period": "year"})
    assert plans[0].price == catalog.Price(90, "ILS", "year")
