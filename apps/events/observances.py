"""Observances (package D, docs/calendar-design.md): each country's public holidays, national days and volunteering and giving days, computed by rule from that country's own file, data/countries/<cc>/observances.json. No shared file and no fallback: a country without its file has none."""

import calendar
import json
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from apps.core import data, hebcal

FOLDER = data.ROOT / "countries"
KINDS = {
    "public_holiday": _("Public holiday"),
    "national_day": _("National day"),
    "volunteering": _("Volunteering and giving"),
    "worldwide": _("Worldwide day"),
}
THURSDAY, FRIDAY, SATURDAY, SUNDAY, MONDAY = 3, 4, 5, 6, 0
# Hebrew-date moves; "memorial" is the day before the moved Independence Day, so it is worked out from it.
MOVES = {
    "independence": {FRIDAY: -1, SATURDAY: -2, MONDAY: 1},
    "shoah": {FRIDAY: -1, SUNDAY: 1},
    "av9": {SATURDAY: 1},
    "sigd": {SATURDAY: -2},
}


@dataclass(frozen=True)
class Observance:
    """One observance on its dates, in the visitor's language."""

    id: str
    kind: str
    start: date
    end: date
    title: str
    summary: str
    link: str
    sources: tuple
    estimated: str  # the reason the date is estimated, or empty

    @property
    def kind_label(self):
        return KINDS[self.kind]

    @property
    def days(self):
        return (self.end - self.start).days + 1

    def touches(self, first, last):
        return self.start <= last and self.end >= first


@cache
def _file(code):
    own = FOLDER / code.lower() / "observances.json"
    if not own.is_file():
        return {"entries": []}
    return json.loads(own.read_text(encoding="utf-8"))


def entries(code):
    """The country's own entries (never another country's, never a shared file)."""
    return _file(code or "")["entries"] if code else []


def _nth_weekday(year, month, weekday, n):
    """The n-th weekday (Monday 0) of a month; n of -1 is the last."""
    if n < 0:
        last = date(year, month, calendar.monthrange(year, month)[1])
        return last - timedelta(days=(last.weekday() - weekday) % 7)
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _hebrew(rule, year):
    """The Gregorian day of a Hebrew date in Hebrew year `year`, moved as the rule says."""
    month = rule["month"]
    if month == 12 and hebcal.leap(year):
        month = 13  # Adar II in a leap year (Purim)
    move = rule.get("move", "")
    if move == "memorial":
        return _hebrew({"month": 2, "day": 5, "move": "independence"}, year) - timedelta(days=1)
    day = hebcal.gregorian(year, month, rule["day"])
    return day + timedelta(days=MOVES.get(move, {}).get(day.weekday(), 0))


def starts(rule, year):
    """[(first day, length in days)] of a rule's spans that begin in a Gregorian year."""
    kind = rule["kind"]
    length = rule.get("days", 1)
    if kind == "fixed":
        found = [date(year, rule["month"], rule["day"])]
    elif kind == "nth_weekday":
        day = _nth_weekday(year, rule["month"], rule["weekday"], rule["n"])
        found = [day + timedelta(days=rule.get("plus_days", 0))]
    elif kind == "month":
        found = [date(year, rule["month"], 1)]
        length = calendar.monthrange(year, rule["month"])[1]
    elif kind == "hebrew":
        found = [_hebrew(rule, hebrew) for hebrew in (year + 3760, year + 3761)]
    elif kind == "dates":
        found = [date.fromisoformat(text) for text in rule["dates"]]
    else:
        raise ValueError(f"unknown observance rule {kind}")
    return [(day, length) for day in found if day.year == year]


@cache
def _year(code, year):
    """[(entry, first day, last day)] of one country's entries that begin in a Gregorian year."""
    spans = []
    for entry in entries(code):
        for day, length in starts(entry["rule"], year):
            spans.append((entry, day, day + timedelta(days=length - 1)))
    return spans


def _keys(language):
    """The data-file keys to try for a language code, the full code first: "pt-br" then "pt", "zh-hans" then "zh" (BV-LANG4)."""
    full = (language or "en").lower()
    return (full, full.split("-")[0]) if "-" in full else (full,)


def _text(entry, language):
    text = entry["text"]
    for key in _keys(language):
        if text.get(key):
            return text[key]
    return text["en"]


def _reason(estimated, language):
    for key in _keys(language):
        if estimated.get(f"reason_{key}"):
            return estimated[f"reason_{key}"]
    return estimated.get("reason", "")


def between(code, first, last, language=None):
    """The country's observances whose dates touch `first` to `last` (inclusive), in date order."""
    language = language or get_language() or "en"
    found = []
    for year in range(first.year - 1, last.year + 1):
        for entry, start, end in _year(code, year):
            if start <= last and end >= first:
                text = _text(entry, language)
                estimated = entry.get("estimated") or {}
                found.append(
                    Observance(
                        id=entry["id"],
                        kind=entry["kind"],
                        start=start,
                        end=end,
                        title=text["title"],
                        summary=text.get("summary", ""),
                        link=entry.get("link", ""),
                        sources=tuple(entry.get("sources", ())),
                        estimated=_reason(estimated, language),
                    )
                )
    return sorted(found, key=lambda item: (item.start, item.end, item.id))


def by_day(code, first, last, language=None):
    """{date: [observances]} for each day from `first` to `last`; a span is listed on each of its days."""
    found = {}
    for item in between(code, first, last, language):
        day = max(item.start, first)
        while day <= min(item.end, last):
            found.setdefault(day, []).append(item)
            day += timedelta(days=1)
    return found
