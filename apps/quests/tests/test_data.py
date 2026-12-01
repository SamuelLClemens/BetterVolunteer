"""GM1 data: data/quests.json is well formed. Every first step has a link that exists, every window rule is known, every skill and cause exists, and every text sits where the translation tool looks for it. The shipped switches are pinned: the feature ON for adults, minors and sharing OFF (legal items 86 and 145 for minors, 144 for sharing)."""

import json

from django.urls import reverse

from apps.events import causes
from apps.quests import config, steps

DATA = json.loads(config.SOURCE.read_text(encoding="utf-8"))
SKILLS = {
    skill["key"]
    for group in json.loads((config.SOURCE.parent / "skills.json").read_text(encoding="utf-8"))[
        "groups"
    ]
    for skill in group["skills"]
}
KINDS = {"fixed", "nth_weekday", "holiday", "national_day"}


def labels(node):
    """The texts scripts/i18n.py extracts from a data file: every string under a `label` key."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "label" and isinstance(value, str):
                yield value
            else:
                yield from labels(value)
    elif isinstance(node, list):
        for item in node:
            yield from labels(item)


def test_the_shipped_switches():
    assert (DATA["enabled"], DATA["minors_enabled"], DATA["share_enabled"]) == (True, False, False)
    assert config.settings().enabled and not config.settings().minors_enabled


def test_the_five_first_steps_each_link_to_a_page_that_exists():
    keys = [step["key"] for step in DATA["first_steps"]]
    assert keys == ["profile", "causes", "saved_search", "first_signup", "first_checkin"]
    assert all(reverse(steps.LINKS[key]) for key in keys)


def test_seasonal_quests_are_well_formed():
    ids = [item["id"] for item in DATA["seasonal"]]
    assert len(ids) == len(set(ids)) and {"mlk-day", "giving-tuesday", "good-deeds-day"} <= set(ids)
    for item in DATA["seasonal"]:
        assert set(item["countries"]) <= {"US", "IL"} and item["window"]["kind"] in KINDS
        assert item.get("cause", "") == "" or causes.valid(item["cause"])
        assert item["min_minutes"] >= 1 and item["window"].get("before_days", 0) >= 0


def test_skill_quests_name_real_skills_once():
    skills = [item["skill"] for item in DATA["skills"]]
    assert set(skills) <= SKILLS and len(skills) == len(set(skills))


def test_every_text_is_where_the_translation_tool_finds_it():
    assert len(list(labels(DATA))) == 2 * (
        len(DATA["first_steps"])
        + len(DATA["seasonal"])
        + len(DATA["skills"])
        + len(DATA["milestones"])
    )
    for section in ("first_steps", "seasonal", "skills", "milestones"):
        for item in DATA[section]:
            assert item["label"] and item["text"]["label"]


def test_the_settings_read_the_file_and_fall_back_to_off_when_it_cannot(monkeypatch, tmp_path):
    config.settings.cache_clear()
    try:
        monkeypatch.setattr(config, "SOURCE", tmp_path / "missing.json")
        off = config.settings()
        assert (off.enabled, off.minors_enabled, off.share_enabled) == (False, False, False)
    finally:
        monkeypatch.undo()
        config.settings.cache_clear()
    assert config.settings().enabled
