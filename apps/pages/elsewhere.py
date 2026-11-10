"""Other opportunities (slice R1a, docs/RESEARCH.md 6.9): the volunteering platforms of the visitor's market and its few dated national days, read from data/external-links.json and data/national-days.json. Nothing is copied but names, dates, links and our own words. Each file has its own switch (`enabled`, OFF); the page is hidden until one is on."""

import json
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from django.utils import timezone

from apps.core import markets

DATA = Path(__file__).resolve().parent.parent.parent / "data"
LINKS = DATA / "external-links.json"
DAYS = DATA / "national-days.json"


@dataclass(frozen=True)
class Platform:
    name: str
    link: str
    text: str


@dataclass(frozen=True)
class NationalDay:
    title: str
    summary: str
    date: date
    through: date | None
    source: str
    link: str


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _text(entry, field, code, where):
    """One line in the page's language, English when that language has none."""
    texts = entry[field]
    if "en" not in texts or not all(isinstance(value, str) and value for value in texts.values()):
        raise ValueError(f"{where}: {field} needs a non-empty English line (en) and no empty one")
    return texts.get(code) or texts["en"]


def _link(entry, where):
    link = entry["link"]
    if not (isinstance(link, str) and link.startswith("https://")):
        raise ValueError(f"{where}: link must be an https address")
    return link


@cache
def _links():
    data = _read(LINKS)
    for market in data["markets"]:
        if market not in markets.MARKETS:
            raise ValueError(f"data/external-links.json: unknown market {market}")
    return data


@cache
def _days():
    data = _read(DAYS)
    for entry in data["days"]:
        where = f"data/national-days.json {entry.get('id', '?')}"
        _link(entry, where)
        if not entry.get("source") or not set(entry["markets"]) <= set(markets.MARKETS):
            raise ValueError(f"{where}: needs a source and known markets")
        first = date.fromisoformat(entry["date"])
        last = date.fromisoformat(entry.get("through") or entry["date"])
        if not first <= last <= date.fromisoformat(entry["expires"]):
            raise ValueError(f"{where}: date, through and expires must not run backwards")
    return data


def links_on():
    """The platform list's switch (legal item 60)."""
    return bool(_links()["enabled"])


def days_on():
    """The national days' switch (legal item 59)."""
    return bool(_days()["enabled"])


def is_open():
    """The page exists only while at least one of its two switches is on; otherwise it answers 404 and is in no menu and no sitemap."""
    return links_on() or days_on()


def platforms(market, code):
    """The platforms of a market, in the file's order; none while their switch is off."""
    if not links_on():
        return []
    where = "data/external-links.json"
    return [
        Platform(
            entry["name"],
            _link(entry, f"{where} {entry['name']}"),
            _text(entry, "text", code, f"{where} {entry['name']}"),
        )
        for entry in _links()["markets"].get(market, [])
    ]


def coming_up(market, code, today=None):
    """The market's national days that have not expired, soonest first; none while their switch is off."""
    if not days_on():
        return []
    today = today or timezone.localdate()
    found = [
        NationalDay(
            _text(entry, "title", code, entry["id"]),
            _text(entry, "summary", code, entry["id"]),
            date.fromisoformat(entry["date"]),
            date.fromisoformat(entry["through"]) if entry.get("through") else None,
            entry["source"],
            entry["link"],
        )
        for entry in _days()["days"]
        if market in entry["markets"] and date.fromisoformat(entry["expires"]) >= today
    ]
    return sorted(found, key=lambda day: day.date)
