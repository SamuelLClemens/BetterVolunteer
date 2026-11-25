"""The Get help switches, lists and crisis lines read from data/gethelp.json: shipped OFF, both crisis lines present, the search needing both switches and a country with lines, and a bad file keeping everything off."""

import json

import pytest

from apps.gethelp import config


@pytest.fixture
def source(monkeypatch, tmp_path):
    """`source(text)`: make the reader use this text as the data file for one test."""

    def use(text):
        file = tmp_path / "gethelp.json"
        file.write_text(text, encoding="utf-8")
        monkeypatch.setattr(config, "SOURCE", file)
        config.settings.cache_clear()

    yield use
    config.settings.cache_clear()


def shipped():
    return json.loads(config.SOURCE.read_text(encoding="utf-8"))


def test_the_shipped_file_is_off_and_holds_both_crisis_lines():
    current = config.settings()
    assert current.services_enabled is False
    assert current.search_enabled is False
    us, il = current.lines_for("US"), current.lines_for("IL")
    assert [(line.number, line.tel) for line in us] == [("988", "988")]
    assert [(line.number, line.tel) for line in il] == [("1201", "1201")]
    assert "988" in us[0].name and "ERAN" in il[0].name
    assert current.lines_for("FR") == ()


def test_the_lists_hold_unique_keys_and_the_helpers_find_them():
    current = config.settings()
    assert len(current.needs) >= 10 and len(current.languages) >= 10 and len(current.access) >= 6
    for options in (current.needs, current.languages, current.access):
        assert len({item.key for item in options}) == len(options)
    assert current.need("food").label == "Food"
    assert current.language("he").label == "Hebrew"
    assert current.access_mark("wheelchair").label == "Wheelchair accessible"
    assert current.need("nope") is None and current.language("") is None


def test_the_search_needs_both_switches_and_a_country_with_crisis_lines(help_switch):
    help_switch(search_enabled=True)
    assert not config.settings().search_on  # services are off
    help_switch(services_enabled=True, search_enabled=False)
    assert not config.settings().search_on
    help_switch(search_enabled=True)
    current = config.settings()
    assert current.search_for("US") and current.search_for("IL")
    assert not current.search_for("FR") and not current.search_for("")


def test_a_file_that_cannot_be_read_keeps_everything_off(source):
    source("{ not json")
    current = config.settings()
    assert current == config.Settings()
    assert not current.services_enabled and not current.search_on and current.needs == ()


def test_a_valid_edit_turns_a_switch_on(source):
    data = shipped()
    data["services_enabled"] = True
    data["search_enabled"] = True
    source(json.dumps(data))
    assert config.settings().search_for("US")


@pytest.mark.parametrize(
    "edit",
    [
        lambda d: d["needs"].append({"key": "food", "label": "Again"}),  # a key used twice
        lambda d: d["needs"][0].update(key="Food"),  # a key must be plain lower case
        lambda d: d["languages"][0].update(label=""),
        lambda d: d["access"].clear(),
        lambda d: d["crisis"]["US"][0].update(number="call us"),
        lambda d: d["crisis"]["IL"].clear(),
        lambda d: d["crisis"].update(usa=[]),
        lambda d: d.update(max_results=0),
        lambda d: d.update(max_services="many"),
        lambda d: d.pop("stale_days"),
        lambda d: d.update(services_enabled="yes"),  # not true: stays off, the rest still reads
    ],
)
def test_a_wrong_entry_falls_back_to_everything_off(source, edit):
    data = shipped()
    data["services_enabled"] = True
    edit(data)
    source(json.dumps(data))
    current = config.settings()
    assert not current.services_enabled
    if current.needs:  # only the last case reads on: it is off because the value is not true
        assert current.crisis
