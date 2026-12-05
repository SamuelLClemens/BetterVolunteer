"""OF1: every source in the code has a row with its verdict (PERMITTED for a live source) in docs/opportunity-sources.md, a switch in the code and in the data file, and a source that is not PERMITTED cannot be switched on."""

import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.external import config, icsparse, providers

ROOT = Path(__file__).resolve().parents[3]
DOC = (ROOT / "docs" / "opportunity-sources.md").read_text()


@pytest.mark.parametrize("name", sorted(providers.PROVIDERS))
def test_each_source_has_a_permitted_row_and_a_switch(name):
    rows = [line for line in DOC.splitlines() if f"`{name}_enabled`" in line]
    verdict = providers.PROVIDERS[
        name
    ].verdict  # OF3: a PARTNER slot is listed too, with its own verdict
    assert rows and all(verdict in row for row in rows)
    assert hasattr(config.Settings(), f"{name}_enabled")
    assert f"{name}_enabled" in json.loads((ROOT / "data" / "external_feeds.json").read_text())


def test_a_source_that_is_not_permitted_never_runs(monkeypatch):
    barred = replace(providers.PROVIDERS["nps"], verdict="COUNSEL")
    monkeypatch.setitem(providers.PROVIDERS, "nps", barred)
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), nps_enabled=True))
    assert config.provider_on("nps") is False
    assert config.providers_on() == []


def test_the_dry_run_prints_counts_and_writes_nothing(monkeypatch, capsys):
    day = icsparse.Day.__new__(icsparse.Day)
    day.local_date, day.title = "2026-12-05", "Trail day"
    result = icsparse.Result(days=[day], dropped=Counter({"past": 2}))
    monkeypatch.setattr(providers.Provider, "fetch_days", lambda self, now, settings: result)
    call_command("refresh_external_feeds", dry_run="nps")  # no database mark: any write would raise
    out = capsys.readouterr().out
    assert "nps: 1 days" in out and "Trail day" in out and "nothing written" in out
