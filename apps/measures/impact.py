"""What the public Impact and Donate page prints for one country (DN1): each total as a figure or "Fewer than 10", the value of time, the partners and the Donate button's state. The floor is the staff page's (rules.py): no number under ten is printed, and a value worked out from hours is printed only when its hours are."""

from dataclasses import asdict, dataclass
from decimal import Decimal

from django.core.cache import cache
from django.utils.translation import gettext_lazy as _

from apps.rewards import pledges

from . import impact_config, rules, services, totals, windows

COMING = _("Coming soon")
NAMES_SHOWN = 12


@dataclass(frozen=True)
class Tile:
    key: str
    label: object
    cell: rules.Cell
    note: object = ""  # one line under the figure, or empty


def _counted(country):
    """The totals of one country, kept for `cache_seconds` (a public page must not scan every hour row on each visit); only whole numbers are kept, the floor is applied after."""
    seconds = impact_config.settings().cache_seconds
    key = f"measures:impact:{country}"
    found = cache.get(key) if seconds else None
    if found is None:
        found = asdict(totals.for_country(country, windows.current()))
        if seconds:
            cache.set(key, found, seconds)
    return totals.Totals(**found)


def value_cell(count, country):
    """The value of the verified time: hours times the owner's rate for this country, printed only when the hours are (a printed value must never let a reader work back to hidden hours)."""
    rate = impact_config.rate(country)
    if rate is None:
        return rules.Cell(COMING, "absent")
    whole_hours = count.minutes // 60
    if whole_hours < rules.FLOOR:
        return rules.Cell(rules.HIDDEN, "hidden")
    amount = int(Decimal(whole_hours) * rate)
    return rules.Cell(f"{impact_config.SYMBOLS.get(country, '')}{amount:,}", "value")


def tiles(count, country):
    month = rules.hours(count.month_minutes)
    return (
        Tile(
            "hours",
            _("Verified volunteer hours"),
            rules.hours(count.minutes),
            ""
            if month.state == "hidden"
            else _("%(hours)s of them in the last full month") % {"hours": month.text},
        ),
        Tile("days", _("Volunteer days done"), rules.count(count.days)),
        Tile("nonprofits", _("Nonprofits"), rules.count(count.nonprofits)),
        Tile("members", _("Active members"), rules.count(count.members)),
        Tile("given", _("Benefits members have used"), rules.count(count.given)),
        Tile("donated", _("Benefits donated to the Community Pool"), rules.count(count.donated)),
        Tile(
            "value",
            _("Value of the time given"),
            value_cell(count, country),
            _("Verified hours times a standard value of one volunteer hour."),
        ),
    )


def partners(count, country):
    """The businesses that gave benefits: a number, and their names only once there are ten (a short list would show the number)."""
    names = ()
    if count.businesses >= rules.FLOOR:
        found = pledges.listed().filter(org__country=country).order_by("org__name")
        names = tuple(row.org.name for row in found[:NAMES_SHOWN])
    return {
        "businesses": rules.count(count.businesses),
        "nonprofits": rules.count(count.nonprofits),
        "names": names,
    }


def page(country):
    """The page's context: one country alone, as the market chooses it."""
    count = _counted(country)
    return {
        "country_name": services.NAMES.get(country, country),
        "tiles": tiles(count, country),
        "partners": partners(count, country),
        "donate_open": impact_config.donate_open(),
        "donate_url": impact_config.settings().donate_url,
    }
