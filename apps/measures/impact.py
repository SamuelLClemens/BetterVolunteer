"""What the public Impact and Donate page prints for one country (DN1): each total as a figure or "Fewer than 10", the partner counts and the Donate button's state. The floor is the staff page's (rules.py): no number under ten is printed. No hour is given a money value here (the owner's ruling of 2026-11-30; legal item 554; a business's own pledge per hour is separate, item 555)."""

from dataclasses import asdict, dataclass

from django.core.cache import cache
from django.utils.translation import gettext_lazy as _

from . import impact_config, rules, services, totals, windows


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
    )


def partners(count):
    """The partners' counts, each under the same floor: nonprofits that verify hours and businesses that gave benefits. No names are printed (a short list would show the number)."""
    return {
        "businesses": rules.count(count.businesses),
        "nonprofits": rules.count(count.nonprofits),
    }


def page(country):
    """The page's context: one country alone, as the market chooses it."""
    count = _counted(country)
    shown, given = tiles(count, country), partners(count)
    cells = [tile.cell for tile in shown] + list(given.values())
    return {
        "country_name": services.NAMES.get(country, country),
        "tiles": shown,
        "partners": given,
        # Every total still under the floor: one "just starting" line instead of a wall of floor labels. It prints no number.
        "starting": not any(cell.state == "value" for cell in cells),
        "donate_open": impact_config.donate_open(),
        "donate_url": impact_config.settings().donate_url,
    }
