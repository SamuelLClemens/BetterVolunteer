"""What differs between countries besides language (slice CS4, docs/MASTER-PLAN.md 6.2): the unit distances are shown in and the radii a search offers, the first day of the week and the weekend, the time zones a nonprofit picks from, and the days of rest. Each is a file in data/countries/<cc>/ read through `data.load` with the country named, so the two-market site (BV_COUNTRY unset) and a country's own instance read the same files. A code with no file of its own is read as the United States (the owner's default, 2026-11-06)."""

from dataclasses import dataclass
from datetime import date, timedelta

from . import data

FALLBACK = "US"
DAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)  # ISO weekday = index + 1, Python's weekday() = index


def _of(name, code):
    """The country whose file `name` is read: the one named when it has that file, else the fallback."""
    code = (code or "").upper()
    return code if data.path(name, code).is_file() else FALLBACK


def codes():
    """The countries that have a country.json (upper-case codes): a country is a folder of data/countries."""
    return tuple(
        sorted(
            path.parent.name.upper() for path in (data.ROOT / "countries").glob("*/country.json")
        )
    )


def facts(code):
    """The parsed data/countries/<cc>/country.json (a read-only value: callers copy before changing)."""
    return data.load("country", _of("country", code))


@dataclass(frozen=True)
class Distance:
    unit: str  # "mi" or "km"
    radii: tuple
    default: int


def distance(code):
    row = facts(code)["distance"]
    return Distance(row["unit"], tuple(int(v) for v in row["radii"]), int(row["default"]))


def units():
    """{country: (unit, radii, default)}: every country's distance settings, as the search forms read them."""
    return {code: (d.unit, d.radii, d.default) for code in codes() for d in (distance(code),)}


def first_weekday(code):
    """Python's weekday number (Monday 0 to Sunday 6) the calendar's week starts on."""
    return DAYS.index(facts(code)["week"]["first_day"])


def weekend(code):
    """The weekend as ISO weekday numbers (Monday 1 to Sunday 7)."""
    return tuple(DAYS.index(name) + 1 for name in facts(code)["week"]["weekend"])


def time_zones(code):
    """The zones a nonprofit of this country picks from, the default first."""
    return tuple(facts(code)["time_zones"])


def default_time_zone(code):
    return time_zones(code)[0]


@dataclass(frozen=True)
class Rest:
    """The weekly rest and the days of rest of a country."""

    weekly: int  # ISO weekday of the weekly rest (Saturday 6)
    from_hour: int  # the evening before it begins to count from this hour
    days: tuple  # the dates of the days of rest

    @property
    def eves(self):
        return tuple(day - timedelta(days=1) for day in self.days)


def rest(code):
    """The weekly rest and days of rest of a country, or None where it has no holidays file: Find offers "Not on Shabbat or holidays" only where this answers."""
    code = (code or "").upper()
    if not data.path("holidays", code).is_file():
        return None
    row = data.load("holidays", code)
    return Rest(
        DAYS.index(row["weekly_rest"]) + 1,
        int(row["rest_from_hour"]),
        tuple(date.fromisoformat(day["date"]) for day in row["days"]),
    )
