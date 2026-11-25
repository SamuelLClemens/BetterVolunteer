"""The Get help search (slice NP3, legal item 91 (b)): the listings of ONE country's approved nonprofits, by need, area (launch metro), language and accessibility. It only reads: no row, no cookie and no count of what anyone looked for. Areas work as in the directory of BZ1: a nonprofit's city text is placed in a metro of its country, and one in no listed metro goes under Other places."""

from dataclasses import dataclass

from django.utils.http import urlencode

from apps.nearme.places import fold
from apps.orgs import metros

from . import config, listing
from .models import HelpService

READ_CAP = 2000  # services read for one country and need; a longer list is cut here (NOTES: move the area filter into the database)


@dataclass(frozen=True)
class Query:
    country: str
    need: str = ""
    metro: str = ""
    language: str = ""
    access: tuple = ()


@dataclass(frozen=True)
class Group:
    metro: object  # a metros.Metro, or None for the nonprofits in no listed metro
    listings: list

    @property
    def key(self):
        return self.metro.id if self.metro else "other"


@dataclass(frozen=True)
class Result:
    groups: list
    chips: list  # (Metro, count) for every area that has a match, the biggest first
    chosen: object  # the Metro the visitor picked, or None
    total: int  # matches in the areas listed, which may exceed what is shown
    shown: int


def parse(get, country):
    """The Query a request's address names. A value the lists do not hold (a need, an area, a language, a mark) is ignored, never an error."""
    current = config.settings()
    need = get.get("need", "")
    metro = get.get("metro", "")
    language = get.get("language", "")
    return Query(
        country=country,
        need=need if current.need(need) else "",
        metro=metro if metros.get(metro, country) else "",
        language=language if current.language(language) else "",
        access=tuple(item.key for item in current.access if item.key in set(get.getlist("access"))),
    )


def address(query, **changes):
    """The query string of a link that keeps what the visitor chose and changes `changes` (need, metro, language, access). The need is always written, so an empty one still means "search"."""
    values = {
        "need": query.need,
        "metro": query.metro,
        "language": query.language,
        "access": query.access,
        **changes,
    }
    pairs = [("need", values["need"] or "")]
    pairs += [(name, values[name]) for name in ("metro", "language") if values[name]]
    pairs += [("access", key) for key in values["access"]]
    return "?" + urlencode(pairs)


def _matches(row, query):
    if query.language and query.language not in row.languages:
        return False
    return set(query.access) <= set(row.access)


def run(query, today=None):
    """The listings a Query names: the visible services of this country's approved nonprofits, by area, each area in the order of the nonprofits' names."""
    current = config.settings()
    rows = HelpService.objects.filter(
        hidden=False,
        org__kind="nonprofit",
        org__status="approved",
        org__country=query.country,
    ).select_related("org")
    if query.need:
        rows = rows.filter(need=query.need)
    placed = {}
    for row in rows.order_by("id")[:READ_CAP]:
        if _matches(row, query):
            placed.setdefault(metros.metro_id_of(query.country, row.org.city), []).append(row)
    chips = sorted(
        (
            (metros.get(metro_id, query.country), len(group))
            for metro_id, group in placed.items()
            if metro_id
        ),
        key=lambda chip: (-chip[1], chip[0].name),
    )
    chosen = metros.get(query.metro, query.country) if query.metro else None
    if chosen:
        wanted = [(chosen, placed.get(chosen.id, []))]
    else:
        wanted = [(metro, placed[metro.id]) for metro, _count in chips]
        if placed.get(""):
            wanted.append((None, placed[""]))
    left = current.max_results
    groups = []
    for metro, group in wanted:
        group = sorted(group, key=lambda row: (fold(row.org.name), fold(row.name)))[:left]
        left -= len(group)
        if group:
            groups.append(Group(metro, listing.build_many(group, today=today)))
    total = sum(len(group) for _metro, group in wanted)
    return Result(groups, chips, chosen, total, current.max_results - left)
