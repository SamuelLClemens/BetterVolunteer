"""Launch metros (slice SU1): which cities make one metro area, read from data/metros.json (DRAFT). A text a register, a nonprofit or a member wrote ("Brooklyn, NY", "Tel Aviv", "תל אביב-יפו") is placed in one metro of ONE country, or in none; two countries never share a metro."""

from dataclasses import dataclass
from functools import cache

from apps.core import data
from apps.nearme.places import fold


@dataclass(frozen=True)
class Metro:
    id: str
    country: str
    name: str
    cities: tuple  # the spellings the file lists, as written
    aliases: tuple

    def registry_cities(self):
        """The exact city texts a register writes for this metro ("Brooklyn, NY"; an Israeli city as listed), for a database filter that can use the city index."""
        return tuple(dict.fromkeys((*self.cities, *self.aliases)))


@cache
def all_metros():
    return tuple(
        Metro(
            id=row["id"],
            country=row["country"],
            name=row["name"],
            cities=tuple(row["cities"]),
            aliases=tuple(row.get("aliases", ())),
        )
        for row in data.load("metros")["metros"]
    )


def for_country(country):
    """Only this country's metros: the one place a country's metros are chosen."""
    return tuple(m for m in all_metros() if m.country == country)


def get(metro_id, country=None):
    """The metro with this id (inside `country` when given), or None."""
    return next(
        (m for m in all_metros() if m.id == metro_id and country in (None, m.country)), None
    )


@cache
def _index(country):
    """(full, bare): folded 'city st' (or an Israeli city) to a metro id; folded bare city to a metro id only when one metro owns that name."""
    full, bare_owners = {}, {}
    for metro in for_country(country):
        for city in metro.registry_cities():
            full.setdefault(fold(city), metro.id)
            name = city.rsplit(",", 1)[0] if country == "US" and "," in city else city
            bare_owners.setdefault(fold(name), set()).add(metro.id)
    bare = {key: next(iter(ids)) for key, ids in bare_owners.items() if len(ids) == 1}
    return full, bare


def metro_id_of(country, text):
    """The id of the metro one free text names inside one country, or "". A United States text with a state ("Austin, TX") matches only that state's city; a bare name ("Brooklyn") only when one metro owns it."""
    text = (text or "").strip()
    if not text:
        return ""
    full, bare = _index(country)
    key = fold(text)
    return full.get(key) or bare.get(key, "")


def metro_of(country, text):
    """The Metro one free text names inside one country, or None."""
    return get(metro_id_of(country, text), country)
