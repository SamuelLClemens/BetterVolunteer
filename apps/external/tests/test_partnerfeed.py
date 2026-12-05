"""OF3: the Israel partner slot reads our own JSON shape, keeps only the listed fields, and never runs without a PERMITTED verdict, an address and its switch."""

import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from apps.external import config, netguard, partnerfeed, providers

NOW = datetime(2030, 3, 1, 12, 0, tzinfo=UTC)


def event(**extra):
    base = {
        "id": "d1",
        "title": "Garden clean-up",
        "start": "2030-03-02T09:00:00+02:00",
        "end": "2030-03-02T12:00:00+02:00",
        "place": "Hadar Park",
        "city": "Haifa",
        "url": "https://partner.example/days/d1",
        "description": "Call Dana on 050-555-0100",
        "contact": "dana@example.com",
    }
    return {**base, **extra}


def parse(*events):
    return partnerfeed.parse(
        json.dumps({"events": list(events)}), NOW, horizon_days=180, max_events=500
    )


def test_a_day_keeps_only_the_listed_fields_in_jerusalem_time():
    day = parse(event()).days[0]
    assert day.starts_at == datetime(2030, 3, 2, 7, 0, tzinfo=UTC)
    assert day.ends_at == datetime(2030, 3, 2, 10, 0, tzinfo=UTC)
    assert day.timezone == "Asia/Jerusalem" and str(day.local_date) == "2030-03-02"
    assert (day.title, day.place, day.city) == ("Garden clean-up", "Hadar Park", "Haifa")
    assert day.url == "https://partner.example/days/d1"
    assert day.summary == "" and "050" not in repr(day) and "dana@" not in repr(day)


def test_rows_without_an_id_title_or_offset_and_rows_outside_the_window_are_dropped():
    r = parse(
        event(id=""),
        event(id="2", title=" "),
        event(id="3", start="2030-03-02T09:00:00"),
        event(id="4", start="2020-01-01T09:00:00+02:00", end="2020-01-01T10:00:00+02:00"),
        event(id="5", start="2031-03-02T09:00:00+02:00", end=None),
        event(id="6", url="javascript:alert(1)"),
    )
    assert [d.external_id for d in r.days] and len(r.days) == 1
    assert r.days[0].url == ""
    assert r.dropped["no_title_or_time"] == 3 and r.dropped["outside_window"] == 2


def test_a_document_that_is_not_the_shape_is_refused():
    for body in ("not json", "[]", json.dumps({"events": "x"})):
        with pytest.raises(netguard.FetchError):
            partnerfeed.parse(body, NOW, horizon_days=180, max_events=500)


def test_nothing_is_read_while_the_address_is_empty():
    with pytest.raises(netguard.FetchError):
        partnerfeed.fetch_days(NOW, config.Settings())


def test_the_slot_never_runs_while_it_is_partner_even_when_switched_on(monkeypatch):
    assert providers.PROVIDERS["partner_il"].verdict == "PARTNER"
    on = replace(config.Settings(), partner_il_enabled=True, partner_il_url="https://p.example/f")
    monkeypatch.setattr(config, "settings", lambda: on)
    assert config.provider_on("partner_il") is False
    assert "partner_il" not in config.providers_on()


def test_the_shipped_file_has_the_slot_off_and_empty():
    shipped = json.loads((config.SOURCE).read_text())
    assert shipped["partner_il_enabled"] is False and shipped["partner_il_url"] == ""
