"""The switches and numbers of company volunteering: every part is OFF as shipped, a file that cannot be read keeps them off, and nothing lowers the floor."""

import json

from apps.company import config
from apps.measures import rules


def fresh(monkeypatch, tmp_path, text):
    """Read `text` as if it were data/company.json."""
    path = tmp_path / "company.json"
    path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(config, "SOURCE", path)
    config.settings.cache_clear()
    try:
        return config.settings()
    finally:
        config.settings.cache_clear()


def shipped():
    return json.loads(config.SOURCE.read_text(encoding="utf-8"))


def test_every_part_is_off_as_shipped():
    data = shipped()
    flags = [key for key, value in data.items() if isinstance(value, bool)]
    assert sorted(flags) == [
        "grants_enabled",
        "join_enabled",
        "public_enabled",
        "team_days_enabled",
        "team_enabled",
    ]
    assert not any(data[key] for key in flags)
    assert config.settings().any_on is False


def test_the_shipped_file_is_marked_draft_and_names_its_legal_items():
    data = shipped()
    assert data["_status"].startswith("DRAFT")
    for item in ("90", "152", "174", "178"):
        assert item in data["_status"]


def test_a_file_that_cannot_be_read_keeps_every_part_off(monkeypatch, tmp_path):
    assert fresh(monkeypatch, tmp_path, "not json") == config.Settings()
    assert fresh(monkeypatch, tmp_path, "{}") == config.Settings()


def test_a_bad_number_keeps_every_part_off(monkeypatch, tmp_path):
    data = shipped() | {"join_enabled": True, "window_days": 3}
    assert fresh(monkeypatch, tmp_path, json.dumps(data)) == config.Settings()
    data = shipped() | {"join_enabled": True, "grant_max_per_hour": "much"}
    assert fresh(monkeypatch, tmp_path, json.dumps(data)).join_enabled is False


def test_a_switch_is_on_only_when_the_file_says_true(monkeypatch, tmp_path):
    data = shipped() | {"join_enabled": True, "team_enabled": "yes"}
    got = fresh(monkeypatch, tmp_path, json.dumps(data))
    assert got.join_enabled is True and got.team_enabled is False and got.any_on is True


def test_public_email_providers_and_the_example_names_are_refused():
    refused = set(config.settings().refused_domains)
    assert {"gmail.com", "outlook.com", "yahoo.com", "walla.co.il", "co.il"} <= refused
    assert {"example.com", "example.org", "example.net"} <= refused


def test_no_data_file_setting_can_lower_the_floor():
    assert rules.FLOOR == 10
    assert not hasattr(config.settings(), "floor")
