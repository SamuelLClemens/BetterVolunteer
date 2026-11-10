"""Browse and count the loaded registers (L7): the totals, and the three levels of the browse pages (a state or district, a city, the organizations of one city), counted from the table and kept in the cache for an hour; a load clears them."""

import logging
from dataclasses import dataclass

from django.core.cache import cache
from django.db import OperationalError, connection, transaction
from django.db.models import Count

from ..models import COUNTRIES, RegistryEntry, RegistryStatus
from . import ADAPTERS, listing
from .regions import UNKNOWN

PAGE = 50  # organizations on one page of a city
TTL = 60 * 60  # seconds a count is kept; a load clears it at once (`invalidate`)
PREFIX = "registry:browse:v1"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Place:
    """A region or a city of a country's list: `key` is what the address carries, `label` what it is called (empty when the register gave none), `count` the active entries under it."""

    key: str
    label: str
    count: int


def _key(*parts):
    return ":".join((PREFIX, *parts))


def _sorted(places, blank):
    """Places in name order, the ones `blank` calls unnamed last."""
    return sorted(places, key=lambda p: (blank(p), p.label.casefold(), p.key))


def _build(country):
    """Count the country's active entries by city in one grouped query, group the cities into regions, and keep every level in the cache. Returns what was kept, by key."""
    adapter = ADAPTERS[country]
    grouped = (
        RegistryEntry.objects.filter(country=country, status=RegistryStatus.ACTIVE)
        .order_by()
        .values("city")
        .annotate(n=Count("*"))
    )
    by_region, cities = {}, {}
    for row in grouped:
        text, n = row["city"], row["n"]
        code = adapter.region(text)
        by_region[code] = by_region.get(code, 0) + n
        cities.setdefault(code, []).append(Place(text, adapter.city_label(text), n))
    places = [Place(code, adapter.region_label(code), n) for code, n in by_region.items()]
    built = {
        _key(country, "regions"): {
            "total": sum(by_region.values()),
            "places": _sorted(places, lambda p: p.key == UNKNOWN),
        }
    }
    for code, found in cities.items():
        built[_key(country, "cities", code)] = _sorted(found, lambda p: p.label == "")
    cache.set_many(built, TTL)
    cache.set(_key(country, "keys"), list(built), TTL)
    return built


def regions(country):
    """{"total": n, "places": [Place]}: the country's first level, counted from the table (cached)."""
    key = _key(country, "regions")
    found = cache.get(key)
    return found if found is not None else _build(country)[key]


def cities(country, region):
    """The cities of one region as Places, or None when the country's list has no such region."""
    if not any(place.key == region for place in regions(country)["places"]):
        return None  # no query for an address nobody could have followed from a page
    key = _key(country, "cities", region)
    found = cache.get(key)
    return found if found is not None else _build(country)[key]


def organizations(country, city, page):
    """The active entries of one city on one page (PAGE a page, in name order). Raises `listing.Slow` when the database gives up."""
    found = RegistryEntry.objects.filter(
        country=country, status=RegistryStatus.ACTIVE, city=city
    ).order_by("name", "identifier")
    start = (page - 1) * PAGE
    try:
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute(f"SET LOCAL statement_timeout = {listing.BUDGET_MS}")
            return list(found[start : start + PAGE])
    except OperationalError as error:
        raise listing.Slow from error


def totals():
    """{country: number of active entries} for the switched-on countries that have any: one grouped count, kept for an hour."""
    key = _key("totals")
    found = cache.get(key)
    if found is None:
        counted = (
            RegistryEntry.objects.filter(status=RegistryStatus.ACTIVE)
            .order_by()
            .values("country")
            .annotate(n=Count("*"))
        )
        found = {
            row["country"]: row["n"]
            for row in counted
            if row["country"] in ADAPTERS and ADAPTERS[row["country"]].enabled and row["n"]
        }
        cache.set(key, found, TTL)
    return found


def summary(first=None):
    """What the landing and nonprofit pages say: {"total": n, "countries": [Place(code, name, n)]} for every country with entries, `first` (the visitor's market) first. None when nothing is loaded, or when the counts cannot be read (a decoration never takes a page down)."""
    try:
        counted = totals()
    except Exception:
        logger.warning("The register totals could not be read", exc_info=True)
        return None
    if not counted:
        return None
    names = {code: str(label) for code, label in COUNTRIES}
    places = [Place(code, names.get(code, code), n) for code, n in counted.items()]
    places.sort(key=lambda p: (p.key != first, p.label))
    return {"total": sum(counted.values()), "countries": places}


def invalidate(country=None):
    """Forget the counts of one country (all when none is named) so that the next read counts again: a load calls this."""
    cache.delete(_key("totals"))
    for code in [country] if country else list(ADAPTERS):
        stale = cache.get(_key(code, "keys")) or []
        cache.delete_many([*stale, _key(code, "keys")])
