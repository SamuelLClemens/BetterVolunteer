"""The public-data sources of dated volunteer opportunities (docs/opportunity-sources.md): one entry each with its market, public name, home page and reader. A source is listed here only after its terms and robots.txt were read and permit reuse; its switch is `<name>_enabled` in data/external_feeds.json."""

from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class Provider:
    name: str  # the switch is f"{name}_enabled"
    label: str  # shown as "From <label>"
    market: str  # IL or US: the one country whose lists show it (M1)
    api: str  # the address we read (kept on the source row)
    home: str  # the fallback link when an entry names no page of its own
    module: str  # a module with `fetch_days(now, settings)` returning an icsparse.Result
    verdict: str = "PERMITTED"  # the row's verdict in docs/opportunity-sources.md; only PERMITTED can be switched on (OF1)

    def fetch_days(self, now, settings):
        return import_module(self.module).fetch_days(now, settings)


PROVIDERS = {
    "nps": Provider(
        name="nps",
        label="National Park Service",
        market="US",
        api="https://developer.nps.gov/api/v1/events",
        home="https://www.nps.gov/",
        module="apps.external.nps",
    ),
    "nycparks": Provider(
        name="nycparks",
        label="NYC Parks",
        market="US",
        api="https://data.cityofnewyork.us/resource/w3wp-dpdi.json",
        home="https://www.nycgovparks.org/events/volunteer",
        module="apps.external.nycparks",
    ),
    # OF3: the Israel slot. PARTNER means it never runs; it becomes PERMITTED only in a pull request that cites the partner's written approval (docs/opportunity-sources.md) and sets the address in data/external_feeds.json.
    "partner_il": Provider(
        name="partner_il",
        label="Partner organisation",
        market="IL",
        api="",
        home="https://bettervolunteer.org/",
        module="apps.external.partnerfeed",
        verdict="PARTNER",
    ),
}


def get(name):
    """The provider of that name, or None (a row left from a provider since removed)."""
    return PROVIDERS.get(name)
