"""The switch file (BZ1, BZ3): it ships with every part off, a file that cannot be read keeps everything off, and a tier rule or a growth window that breaks a rule of the file turns the whole file off."""

import json

import pytest

from apps.bizpage import config

RULES = [
    {"id": "supporter", "months": 0, "people": 0, "offers": 0},
    {"id": "partner", "months": 3, "people": 10, "offers": 0},
    {"id": "champion", "months": 12, "people": 30, "offers": 1},
]


@pytest.fixture
def source(tmp_path, monkeypatch):
    """`source(raw=None, **changes)`: read a copy of the real file with the changes made (or the raw text), and put the reader back afterwards."""
    real = json.loads(config.SOURCE.read_text(encoding="utf-8"))

    def write(raw=None, **changes):
        path = tmp_path / "business_page.json"
        path.write_text(raw if raw is not None else json.dumps({**real, **changes}), "utf-8")
        monkeypatch.setattr(config, "SOURCE", path)
        config.settings.cache_clear()
        return config.settings()

    yield write
    monkeypatch.undo()
    config.settings.cache_clear()


def test_the_real_file_ships_with_every_part_off():
    now = config.settings()
    assert not any(
        (
            now.images_enabled,
            now.contact_enabled,
            now.directory_enabled,
            now.tiers_enabled,
            now.sticker_enabled,
            now.growth_enabled,
        )
    )
    assert now.growth_window_days == 90
    assert [(rule.id, rule.months, rule.people, rule.offers) for rule in now.tiers] == [
        (row["id"], row["months"], row["people"], row["offers"]) for row in RULES
    ]


def test_a_file_that_cannot_be_read_keeps_everything_off(source, tmp_path, monkeypatch):
    assert source(raw="{ not json") == config.Settings()
    monkeypatch.setattr(config, "SOURCE", tmp_path / "missing.json")
    config.settings.cache_clear()
    assert config.settings() == config.Settings()


def test_a_good_file_is_read(source):
    now = source(images_enabled=True, directory_limit=5)
    assert now.images_enabled and not now.contact_enabled and now.directory_limit == 5


def test_only_the_value_true_switches_a_part_on(source):
    assert source(images_enabled="yes", contact_enabled=1).images_enabled is False
    assert config.settings().contact_enabled is False


@pytest.mark.parametrize(
    "tiers",
    [
        [{"id": "supporter", "months": 0, "people": 5, "offers": 0}],  # members between 1 and 9
        [RULES[0], RULES[1], {**RULES[2], "months": 2}],  # easier than the tier below
        [{**RULES[0], "id": "gold"}],  # not a tier we know
        [RULES[1], RULES[0]],  # not lowest first
        [RULES[0], RULES[0]],  # one tier twice
        [{**RULES[0], "months": -1}],
        [{**RULES[0], "months": True}],  # a yes-or-no is not a number
        [{"id": "supporter", "months": 0, "people": 0}],  # a number missing
    ],
)
def test_a_tier_rule_that_breaks_the_rules_turns_the_whole_file_off(source, tiers):
    assert source(images_enabled=True, tiers=tiers) == config.Settings()


def test_a_directory_limit_must_be_a_whole_number_of_one_or_more(source):
    assert source(images_enabled=True, directory_limit=0) == config.Settings()


@pytest.mark.parametrize("days", [0, -5, 731, True, "90", 9.5])
def test_a_growth_window_must_be_one_to_730_whole_days(source, days):
    assert source(growth_enabled=True, growth_window_days=days) == config.Settings()


def test_the_growth_window_is_read(source):
    now = source(growth_enabled=True, growth_window_days=365)
    assert now.growth_enabled and now.growth_window_days == 365
