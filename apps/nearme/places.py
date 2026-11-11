"""Places for near-me search: a typed US ZIP code or city (with or without the state), or an Israeli city in English or Hebrew, becomes one point at city level (data/places.json, GeoNames, CC BY 4.0). Nothing here reads, keeps or logs a visitor's position."""

import json
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from math import cos, radians
from pathlib import Path

from apps.events import geo

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "places.json"
ZIP = re.compile(r"^(\d{5})(?:-\d{4})?$")
ABBREVIATIONS = {
    "st": "saint",
    "ste": "sainte",
    "mt": "mount",
    "ft": "fort",
}  # "St. Louis" and "Saint Louis" are one city
STATE_TAIL = re.compile(r"^(.+?)[\s,]+([A-Za-z]{2})$")


@dataclass(frozen=True)
class Place:
    """One point: its name as the data gives it and where it is (two decimals, about a kilometre)."""

    label: str
    latitude: float
    longitude: float


def fold(text):
    """Lower case, no accents, Hebrew points or punctuation, single spaces: the form two spellings of a name share."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^\w\s]|_", " ", text.casefold())
    return " ".join(ABBREVIATIONS.get(word, word) for word in text.split())


@cache
def _data():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


@cache
def _us_index():
    """folded name -> [(population, state, Place)], the biggest first; the Place label is "City, ST"."""
    index = {}
    for names, state, lat, lng, pop in _data()["US"]["cities"]:
        for name in {
            *names,
            *(n.removesuffix(" City") for n in names),
        }:  # "New York City" is typed "New York"
            index.setdefault(fold(name), []).append(
                (pop, state, Place(f"{names[0]}, {state}", lat, lng))
            )
    for found in index.values():
        found.sort(key=lambda row: -row[0])
    return index


@cache
def _il_index():
    index = {}
    for names, alts, lat, lng, pop in _data()["IL"]["cities"]:
        place = Place(names[0], lat, lng)
        for name in (*names, *alts):
            index.setdefault(fold(name), []).append((pop, "", place))
    for found in index.values():
        found.sort(key=lambda row: -row[0])
    return index


def _us(text):
    zipcode = ZIP.match(text.strip())
    if zipcode:
        row = _data()["US"]["zips"].get(zipcode.group(1))
        return Place(f"{row[2]}, {row[3]}", row[0], row[1]) if row else None
    index = _us_index()
    tail = STATE_TAIL.match(text.strip())
    if tail:
        for _pop, state, place in index.get(fold(tail.group(1)), []):
            if state.casefold() == tail.group(2).casefold():
                return place
    found = index.get(fold(text))
    return found[0][2] if found else None


def locate(country, text):
    """The Place a typed text names inside one country, or None. A US ZIP, "Austin", "Austin, TX" (the biggest of several same-named cities wins when no state is given); Israel by city name, English or Hebrew. A country with no list (other) finds nothing; the other country's names are never tried."""
    text = (text or "").strip()[:80]
    if not text:
        return None
    if country == "US":
        return _us(text)
    if country == "IL":
        found = _il_index().get(fold(text))
        return found[0][2] if found else None
    return None


def distance_km(a_lat, a_lng, b_lat, b_lng):
    """Great-circle distance in kilometres (the formula of the check-in geofence)."""
    return geo.distance_m(a_lat, a_lng, b_lat, b_lng) / 1000


def box(lat, lng, km):
    """(south, north, west, east) around a point, a little wider than a circle of `km`, for the database to cut down before the exact distance."""
    dlat = km / 111.0
    dlng = km / (111.0 * max(cos(radians(lat)), 0.01))
    return lat - dlat, lat + dlat, lng - dlng, lng + dlng
