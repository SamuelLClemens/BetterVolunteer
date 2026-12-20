"""The calendar's month grid: the months that may be shown, the weekday a week starts on, the weeks of a month and each date cell."""

import calendar
import re
from dataclasses import dataclass, field
from datetime import date

from django.utils import dateformat, dates
from django.utils.formats import get_format
from django.utils.http import urlencode
from django.utils.translation import get_language, gettext, ngettext

from apps.core import country

MONTHS_BACK = 12  # the calendar opens this many months before the current one ...
MONTHS_FORWARD = 24  # ... and this many after it
SUNDAY_FIRST = frozenset({"en", "he", "ar", "hi"})  # every other language starts its week on Monday
DOTS_MAX = 3  # dots shown in a cell on a phone (three means three or more; the label and the day list give the count)
TITLES_MAX = 2  # titles shown in a cell on a wide screen, then "and N more"


@dataclass
class Cell:
    """One date in the grid: how it looks, what it says aloud, and where choosing it leads."""

    day: date
    in_month: bool
    is_today: bool
    is_selected: bool
    label: str
    url: str | None  # None when the date's month is outside the months the calendar opens
    count: int = 0
    titles: list = field(default_factory=list)
    more: int = 0
    observances: list = field(
        default_factory=list
    )  # the country's observances on this date (package D); never counted

    @property
    def dots(self):
        return range(min(self.count, DOTS_MAX))

    @property
    def current(self):
        """The `aria-current` value: today first, then the chosen date."""
        return "date" if self.is_today else "true" if self.is_selected else ""


def first_weekday(language=None, market=None):
    """Python's weekday number (Monday 0 to Sunday 6) that starts the week: the country's when a market is named (data/countries/<cc>/country.json, slice CS4), else this language's."""
    if market:
        return country.first_weekday(market)
    code = (language or get_language() or "en").lower()
    sunday = code in SUNDAY_FIRST or code.split("-")[0] in SUNDAY_FIRST
    return calendar.SUNDAY if sunday else calendar.MONDAY


def shift(month, step):
    """The (year, month) that many months after (or, negative, before) this one."""
    index = month[0] * 12 + month[1] - 1 + step
    return index // 12, index % 12 + 1


def allowed(today):
    """(first, last) month the calendar opens, as (year, month) pairs, counted from today."""
    here = (today.year, today.month)
    return shift(here, -MONTHS_BACK), shift(here, MONTHS_FORWARD)


def clamp(month, today):
    """The nearest month the calendar opens."""
    first, last = allowed(today)
    return min(max(month, first), last)


def parse_month(text):
    """(year, month) from "2026-11", else None."""
    found = re.fullmatch(r"(\d{4})-(\d{2})", text or "")
    if found and 1 <= int(found[2]) <= 12 and int(found[1]) >= 1:
        return int(found[1]), int(found[2])
    return None


def parse_day(text):
    """The date from "2026-11-03", else None (including dates that do not exist)."""
    found = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text or "")
    try:
        return date(*(int(part) for part in found.groups())) if found else None
    except ValueError:
        return None


def query(month, day=None, mine=False, view="month", extra=None):
    """A link to a month (and a chosen date) that keeps the Mine filter, the view and the calendar filters (`extra`, a dict); relative to the page."""
    params = {"month": f"{month[0]:04d}-{month[1]:02d}"}
    if day:
        params["day"] = day.isoformat()
    if mine:
        params["mine"] = "1"
    if view == "list":
        params["view"] = "list"
    params.update(extra or {})
    return f"?{urlencode(params, doseq=True)}"


def headings(language=None, market=None):
    """[(full name, short name)] of the weekdays in the order the week runs, in the active language."""
    start = first_weekday(language, market)
    return [(dates.WEEKDAYS[d % 7], dates.WEEKDAYS_ABBR[d % 7]) for d in range(start, start + 7)]


def label(day, count):
    """The spoken name of a date cell, e.g. "Tuesday 3 November 2026, 2 volunteer days"."""
    # English keeps its word order; every other language reads its own DATE_FORMAT (the genitive month of Russian, Hebrew "ב" and so on)
    shape = (
        "l j F Y"
        if (get_language() or "en").startswith("en")
        else "l, " + get_format("DATE_FORMAT")
    )
    when = dateformat.format(day, shape)
    if not count:
        return gettext("%(date)s, no volunteer days") % {"date": when}
    return ngettext(
        "%(date)s, %(count)d volunteer day", "%(date)s, %(count)d volunteer days", count
    ) % {"date": when, "count": count}


def weeks(month, language=None, market=None):
    """The month as whole weeks of dates; the first and last weeks run into the neighbouring months."""
    return calendar.Calendar(first_weekday(language, market)).monthdatescalendar(*month)


def grid(
    month, found, today, selected, mine, language=None, extra=None, market=None, observed=None
):
    """The month as whole weeks of cells; `found` is {date: [volunteer days]} for every date shown, `observed` is {date: [observances]} (optional).

    A cancelled day does not count toward a cell (the day list still shows it as cancelled); an observance never counts.
    """
    observed = observed or {}
    first, last = allowed(today)
    rows = []
    for week in weeks(month, language, market):
        cells = []
        for day in week:
            open_days = [event for event in found.get(day, []) if not event.is_cancelled]
            reachable = first <= (day.year, day.month) <= last
            link = (
                query((day.year, day.month), day, mine, extra=extra) + "#day-panel"
                if reachable
                else None
            )
            marked = observed.get(day, [])
            spoken = label(day, len(open_days))
            if marked:
                spoken = ". ".join([spoken, *(item.title for item in marked)])
            cells.append(
                Cell(
                    day=day,
                    in_month=(day.year, day.month) == month,
                    is_today=day == today,
                    is_selected=day == selected,
                    label=spoken,
                    url=link,
                    count=len(open_days),
                    titles=[event.title for event in open_days[:TITLES_MAX]],
                    more=max(len(open_days) - TITLES_MAX, 0),
                    observances=marked,
                )
            )
        rows.append(cells)
    return rows
