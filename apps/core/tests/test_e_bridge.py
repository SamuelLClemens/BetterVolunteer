"""Package E, the bridge's switches and addresses: data/bridge.json ships every switch OFF, a broken file means OFF, a host comes only from the static table and must be a plain host name, and the address builder refuses every path or host that could make an open redirect or a loop."""

import json
from dataclasses import replace

import pytest

from apps.core import bridge, data


@pytest.mark.shipped_bridge
def test_only_door_only_ships_on_and_each_live_country_has_a_place():
    shipped = bridge.settings()
    assert (shipped.map_enabled, shipped.door_only, shipped.mirror_enabled) == (False, True, False)
    raw = json.loads((data.ROOT / "bridge.json").read_text(encoding="utf-8"))
    assert raw["_status"].startswith("DRAFT")
    assert set(shipped.sites) == set(
        json.loads((data.ROOT / "markets.json").read_text())["markets"]
    )


@pytest.mark.shipped_bridge
def test_a_broken_file_means_off(monkeypatch, tmp_path):
    (tmp_path / "bridge.json").write_text('{"map_enabled": true,', encoding="utf-8")
    monkeypatch.setattr(data, "ROOT", tmp_path)
    bridge.settings.cache_clear()
    try:
        assert bridge.settings() == bridge.Settings()
    finally:
        monkeypatch.undo()
        bridge.settings.cache_clear()


@pytest.mark.shipped_bridge
def test_a_switch_is_on_only_for_the_value_true(monkeypatch, tmp_path):
    raw = {"map_enabled": "yes", "door_only": 1, "mirror_enabled": True, "sites": {}}
    (tmp_path / "bridge.json").write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(data, "ROOT", tmp_path)
    bridge.settings.cache_clear()
    try:
        current = bridge.settings()
        assert (current.map_enabled, current.door_only, current.mirror_enabled) == (
            False,
            False,
            True,
        )
    finally:
        monkeypatch.undo()
        bridge.settings.cache_clear()


def test_hosts_come_from_the_static_table():
    assert bridge.host("US") == "bettervolunteer.org"
    assert bridge.host("IL") == "il.bettervolunteer.org"
    assert bridge.host("FR") == ""  # no file for that country


@pytest.mark.parametrize(
    "value",
    [
        "evil.example.com/x",
        "evil.example.com:8000",
        "user@evil.example.com",
        "https://x.org",
        "x",
        "",
    ],
)
def test_a_host_that_is_not_a_plain_name_is_refused(monkeypatch, value):
    real = data.load
    monkeypatch.setattr(
        data,
        "load",
        lambda name, country=None: {"host": value} if name == "market" else real(name, country),
    )
    assert bridge.host("IL") == ""
    assert bridge.address("IL", "/en/") == ""


@pytest.mark.parametrize(
    "path",
    [
        "//evil.example.com/",
        "/\\evil.example.com",
        "/en/\nLocation: x",
        "/en/ x",
        "en/",
        "",
        "/en/\x7f",
    ],
)
def test_the_address_refuses_an_unsafe_path(path):
    assert bridge.address("IL", path) == ""


def test_the_address_keeps_path_and_query_on_the_named_host_only():
    assert (
        bridge.address("IL", "/en/opportunities/7/?a=1&b=caf%C3%A9")
        == "https://il.bettervolunteer.org/en/opportunities/7/?a=1&b=caf%C3%A9"
    )


@pytest.mark.parametrize("own", ["il.bettervolunteer.org", "IL.bettervolunteer.org:443"])
def test_the_address_refuses_its_own_host_so_nothing_loops(own):
    assert bridge.address("IL", "/en/", own_hosts=(own,)) == ""


def test_the_map_point_is_two_units_a_degree():
    assert bridge.point(-180, 81) == (0, 0)
    assert bridge.point(35.0, 31.5) == (430.0, 99.0)
    assert replace(bridge.Settings(), map_enabled=True).map_enabled
