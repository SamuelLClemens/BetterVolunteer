"""The shortlist of a launch metro (slice SU1): the unclaimed nonprofits most likely to use volunteers, from the registers and the enriched pages, by a documented deterministic score (apps/orgs/NOTES.md "SU1"). It reads only what the registers publish and what R3 already copied; it visits no website and scrapes nothing."""

from collections import Counter
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from . import metros, supply
from .enrich import clean
from .models import Enrichment, RegistryClaim, RegistryEntry, RegistryKind, RegistryStatus


@dataclass(frozen=True)
class Candidate:
    country: str
    identifier: str
    name: str
    city: str
    metro: str
    cause: str  # the cause slug the nonprofit is placed under, "" when none
    score: int
    has_page: bool  # an enriched page with a real mission
    has_address: bool  # a public contact address its own site published


def valid_address(text):
    try:
        validate_email((text or "").strip())
    except ValidationError:
        return False
    return True


def _kinds():
    return [RegistryKind[name.upper()] for name in supply.settings().kinds]


def _pages(country):
    """identifier -> (mission, programs text, address?, revenue) of this country's visible enriched pages with a real mission."""
    rows = Enrichment.objects.filter(country=country, hidden=False).exclude(state="empty")
    found = {}
    for row in rows.values("identifier", "mission", "programs", "email", "revenue"):
        if not row["mission"] or clean.empty_mission(row["mission"]):
            continue
        found[row["identifier"]] = (
            row["mission"],
            " ".join(map(str, row["programs"] or [])),
            valid_address(row["email"]),
            row["revenue"],
        )
    return found


def _claimed(country):
    return set(RegistryClaim.objects.filter(country=country).values_list("identifier", flat=True))


def _entry_score(name, name_alt, page):
    """(score, cause) of one nonprofit; a nonprofit no cause word names scores 0 and is left out."""
    mission, programs, address, revenue = page if page else ("", "", False, None)
    slugs = supply.causes_in(name, name_alt, mission, programs)
    points = supply.cause_points(slugs)
    if not points:
        return 0, ""
    s = supply.settings()
    points += s.page_points if page else 0
    points += s.address_points if address else 0
    points += supply.revenue_score(revenue)
    return points, slugs[0]


def shortlist(metro, size=None):
    """Up to `size` (default: data/supply.json) unclaimed nonprofits of one metro, best first; the order is the score, then the name, then the number, so two runs on one database agree."""
    size = supply.settings().shortlist_size if size is None else size
    claimed, pages = _claimed(metro.country), _pages(metro.country)
    rows = RegistryEntry.objects.filter(
        country=metro.country,
        status=RegistryStatus.ACTIVE,
        kind__in=_kinds(),
        city__in=metro.registry_cities(),
    ).values_list("identifier", "name", "name_alt", "city")
    found = []
    for identifier, name, name_alt, city in rows.iterator(chunk_size=5000):
        if identifier in claimed:
            continue
        score, cause = _entry_score(name, name_alt, pages.get(identifier))
        if score:
            page = pages.get(identifier)
            found.append(
                Candidate(
                    metro.country,
                    identifier,
                    name,
                    city,
                    metro.id,
                    cause,
                    score,
                    page is not None,
                    bool(page and page[2]),
                )  # fmt: skip
            )
    found.sort(key=lambda c: (-c.score, c.name.casefold(), c.identifier))
    return found[:size]


def enriched_unclaimed(country):
    """metro id -> how many unclaimed nonprofits with a real enriched page sit in it (counts of nonprofits, never of people). A page in no listed metro is counted under ""."""
    pages, claimed = _pages(country), _claimed(country)
    counts = Counter()
    wanted = [i for i in pages if i not in claimed]
    for start in range(0, len(wanted), 500):
        rows = RegistryEntry.objects.filter(
            country=country, identifier__in=wanted[start : start + 500]
        ).values_list("city", flat=True)
        for city in rows:
            counts[metros.metro_id_of(country, city)] += 1
    return counts
