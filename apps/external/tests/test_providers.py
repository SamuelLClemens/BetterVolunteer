"""The public-data sources follow the deploy's country: the Israeli instance never fetches the United States National Park Service."""

from dataclasses import replace

import pytest

from apps.external import config, importer


@pytest.fixture
def nps_on(monkeypatch):
    """The National Park Service switch on, as it is in data/external_feeds.json."""
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), nps_enabled=True))


def test_a_deploy_serving_both_markets_keeps_the_national_park_service(nps_on, settings):
    settings.BV_COUNTRY = ""
    assert config.providers_on() == ["nps"]


def test_the_united_states_deploy_keeps_the_national_park_service(nps_on, settings):
    settings.BV_COUNTRY = "US"
    assert config.providers_on() == ["nps"]


def test_the_israeli_deploy_never_fetches_the_national_park_service(nps_on, settings):
    settings.BV_COUNTRY = "IL"
    assert config.providers_on() == []
    assert config.anything_on() is False


def test_the_israeli_deploy_creates_no_provider_source(nps_on, settings):
    settings.BV_COUNTRY = "IL"
    assert importer.provider_sources() == []
