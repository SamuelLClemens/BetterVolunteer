"""The calendar's length and time-of-day choices and how a day falls into them. Since FD1 the filters themselves live on the Find page (apps/nearme/find), which reads these same cut-offs."""

from django.utils.translation import gettext_lazy as _

KM_PER_MILE = 1.609344
LENGTHS = [
    ("", _("Any length")),
    ("short", _("Up to 2 hours")),
    ("half", _("2 to 4 hours")),
    ("long", _("More than 4 hours")),
]
PARTS = [
    ("", _("Any time of day")),
    ("morning", _("Morning (before 12:00)")),
    ("afternoon", _("Afternoon (12:00 to 17:00)")),
    ("evening", _("Evening (from 17:00)")),
]
NAMES = ("cause", "near", "within", "need", "length", "part")


def length_of(event):
    """ "short" up to two hours, "half" up to four, otherwise "long"."""
    hours = (event.ends_at - event.starts_at).total_seconds() / 3600
    return "short" if hours <= 2 else "half" if hours <= 4 else "long"


def part_of(event):
    """The part of the day the day starts in, on the venue's own clock."""
    hour = event.local_start.hour
    return "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"
