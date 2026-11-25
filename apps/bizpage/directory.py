"""The directory of businesses that give back (slice BZ1; legal item 165, OFF): the approved businesses of ONE country whose pledge is live, grouped by launch metro, each with its logo and tier. The caller names the country (M1), so a business is never listed for the other one."""

from dataclasses import dataclass

from apps.orgs import metros
from apps.rewards import pledges

from . import config, pictures, tiers

READ_CAP = 2000  # pledges read for one country; a larger list is cut here (NOTES: move the metro filter into the database)
METRO_PAGE = 200  # the most one chosen metro lists


@dataclass(frozen=True)
class Entry:
    org: object
    pledge: object
    tier: object  # a tiers.Tier or None
    logo: str  # the logo's address or ""


@dataclass(frozen=True)
class Group:
    metro: object  # a metros.Metro, or None for businesses in no listed metro
    entries: list
    total: int  # how many the metro holds, which may exceed the entries shown

    @property
    def key(self):
        return self.metro.id if self.metro else "other"


@dataclass(frozen=True)
class Result:
    groups: list
    chips: list  # (Metro, count) of every metro that has a business, biggest first
    chosen: object  # the Metro the visitor picked, or None


def _order(entry):
    return (-(entry.tier.rank if entry.tier else 0), entry.org.name.casefold())


def build(country, metro_id=""):
    """The groups of one country, the biggest metro first and the unplaced businesses last. `metro_id` naming one of this country's metros lists that metro alone and in full; any other value is ignored."""
    rows = list(
        pledges.listed().filter(org__country=country).select_related("org__logo")[:READ_CAP]
    )
    ranked = tiers.of_many([row.org for row in rows])
    placed = {}
    for row in rows:
        entry = Entry(row.org, row, ranked.get(row.org_id), pictures.logo_address(row.org))
        placed.setdefault(metros.metro_id_of(country, row.org.city), []).append(entry)
    for entries in placed.values():
        entries.sort(key=_order)
    known = [(metros.get(mid, country), entries) for mid, entries in placed.items() if mid]
    known.sort(key=lambda item: (-len(item[1]), item[0].name))
    chips = [(metro, len(entries)) for metro, entries in known]
    chosen = metros.get(metro_id, country) if metro_id else None
    if chosen is not None:
        entries = placed.get(chosen.id, [])
        return Result([Group(chosen, entries[:METRO_PAGE], len(entries))], chips, chosen)
    limit = config.settings().directory_limit
    groups = [Group(metro, entries[:limit], len(entries)) for metro, entries in known]
    if placed.get(""):
        groups.append(Group(None, placed[""][:limit], len(placed[""])))
    return Result(groups, chips, None)
