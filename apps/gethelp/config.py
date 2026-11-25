"""The Get help switches, limits and lists, read once from data/gethelp.json (DRAFT; legal item 91 and items 182 to 188). A file that cannot be read keeps every part off."""

import json
import logging
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "gethelp.json"
KEY = re.compile(r"^[a-z][a-z0-9_]{0,19}$")
NUMBER = re.compile(r"^[0-9*#+ ]{3,16}$")


@dataclass(frozen=True)
class Option:
    key: str
    label: str  # English as the file writes it; a page translates it with gettext


@dataclass(frozen=True)
class Line:
    name: str
    number: str
    what: str

    @property
    def tel(self):
        """The number as a `tel:` link wants it: digits, `*`, `#` and a leading `+`."""
        return re.sub(r"[^0-9*#+]", "", self.number)


@dataclass(frozen=True)
class Settings:
    services_enabled: bool = False  # a nonprofit lists its services and its page shows them (items 91 (a), 182 to 185, 187)
    search_enabled: bool = (
        False  # the Get help search, which also needs services_enabled (items 91 (b), 185, 186)
    )
    max_services: int = 15  # services one nonprofit may list
    max_results: int = 60  # listings one results page shows
    stale_days: int = 365  # a listing unchanged for longer says so
    needs: tuple = ()
    languages: tuple = ()
    access: tuple = ()
    crisis: tuple = ()  # ((country, (Line, ...)), ...)

    @property
    def search_on(self):
        """The search shows only what a nonprofit's page would show, so it needs both switches."""
        return self.search_enabled and self.services_enabled

    def lines_for(self, country):
        """The crisis lines of one country; empty for a country that has none."""
        return next((lines for code, lines in self.crisis if code == country), ())

    def search_for(self, country):
        """True while the search may answer in this country: both switches are on and the country has crisis lines to show (a search never opens without them)."""
        return self.search_on and bool(self.lines_for(country))

    def need(self, key):
        return next((item for item in self.needs if item.key == key), None)

    def language(self, key):
        return next((item for item in self.languages if item.key == key), None)

    def access_mark(self, key):
        return next((item for item in self.access if item.key == key), None)


def _whole(value, key, low=1, high=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise ValueError(f"{key} must be a whole number of {low} or more")
    if high is not None and value > high:
        raise ValueError(f"{key} must be at most {high}")
    return value


def _options(rows, what):
    """One list of the file (needs, languages or access): unique plain keys, a short label each, at least one entry."""
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{what} must be a list with at least one entry")
    seen, found = set(), []
    for row in rows:
        key, label = row["key"], row["label"]
        if not isinstance(key, str) or not KEY.match(key) or key in seen:
            raise ValueError(f"{what}: every key is plain lower case and used once")
        if not isinstance(label, str) or not label.strip() or len(label) > 60:
            raise ValueError(f"{what}: every label is one short line")
        seen.add(key)
        found.append(Option(key, label.strip()))
    return tuple(found)


def _crisis(table):
    """Each country's lines: a name, a number and one sentence about it."""
    if not isinstance(table, dict) or not table:
        raise ValueError("crisis must map a country code to its lines")
    found = []
    for code, rows in table.items():
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2}", code):
            raise ValueError("crisis: a country is written as two capital letters")
        if not isinstance(rows, list) or not rows:
            raise ValueError("crisis: every country needs at least one line")
        lines = []
        for row in rows:
            name, number, what = row["name"], row["number"], row["what"]["label"]
            if not all(isinstance(text, str) and text.strip() for text in (name, number, what)):
                raise ValueError("crisis: a line has a name, a number and a sentence")
            if not NUMBER.match(number.strip()):
                raise ValueError("crisis: a number is digits only")
            lines.append(Line(name.strip(), number.strip(), what.strip()))
        found.append((code, tuple(lines)))
    return tuple(found)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            services_enabled=data["services_enabled"] is True,
            search_enabled=data["search_enabled"] is True,
            max_services=_whole(data["max_services"], "max_services", 1, 100),
            max_results=_whole(data["max_results"], "max_results", 5, 500),
            stale_days=_whole(data["stale_days"], "stale_days", 30, 1825),
            needs=_options(data["needs"], "needs"),
            languages=_options(data["languages"], "languages"),
            access=_options(data["access"], "access"),
            crisis=_crisis(data["crisis"]),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning("data/gethelp.json cannot be read: Get help stays off", exc_info=True)
        return Settings()
