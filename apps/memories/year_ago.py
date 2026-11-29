"""One year ago today (JR1): the member's own entries written on this day last year; the card is the member's alone. 29 February has no day a year earlier, so on 29 February the entries of 28 February show; and on 28 February of the year after a leap year the entries of 29 February show too, so no day's entries are skipped."""

from calendar import isleap
from datetime import date

from django.utils import timezone

from . import config
from .models import Entry


def dates_for(today):
    """Every date whose entries count as written "one year ago" on `today`."""
    year = today.year - 1
    if today.month == 2 and today.day == 29:
        return [date(year, 2, 28)]
    found = [date(year, today.month, today.day)]
    if today.month == 2 and today.day == 28 and isleap(year):
        found.append(date(year, 2, 29))
    return found


def entries_for(user, today=None):
    """The member's entries from one year ago, newest first, at most the configured number."""
    today = today or timezone.localdate()
    rows = Entry.objects.filter(user=user, created_at__date__in=dates_for(today))
    return list(rows[: config.year_ago_max_items()])
