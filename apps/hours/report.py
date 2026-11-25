"""The funder's hours report (L8b, C16 pulled forward): a nonprofit's verified hours for a date range as a CSV a spreadsheet opens with Hebrew and Arabic intact. It reads and never writes; names are display names, never emails; a cell that could run as a formula is made plain text."""

import csv
from datetime import date, timedelta

from django.conf import settings
from django.utils.translation import gettext as _

from .models import HourEntry

MAX_DAYS = 366  # the longest range one report covers
FORMULA_STARTS = (
    "=",
    "+",
    "-",
    "@",
    "\t",
    "\r",
)  # a spreadsheet runs a cell that starts with one of these


def is_open():
    """The switch BV_HOURS_REPORT (legal item 13: may a nonprofit download volunteers' display names with their hours). On by default; set BV_HOURS_REPORT to 0 to turn it off (the owner's decision of 2026-11-17)."""
    return settings.HOURS_REPORT_OPEN


def plain(value):
    """A text cell safe to open in a spreadsheet: a leading quote makes a would-be formula plain text."""
    text = str(value)
    return "'" + text if text.startswith(FORMULA_STARTS) else text


def span(start, end):
    """((first, last), None) as dates, or (None, an error line in words for the page)."""
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        return None, _("Choose a first and a last date.")
    if last < first:
        return None, _("The last date comes before the first.")
    if (last - first) > timedelta(days=MAX_DAYS - 1):
        return None, _("A report covers at most a year.")
    return (first, last), None


def entries(org, first, last):
    """The nonprofit's verified hours worked from first to last, oldest first. An entry a later correction replaced has status Corrected, so it is not counted."""
    return list(
        HourEntry.objects.filter(
            org=org, status="verified", worked_on__gte=first, worked_on__lte=last
        )
        .select_related("user", "event")
        .order_by("worked_on", "id")
    )


def total_minutes(rows):
    return sum(entry.minutes for entry in rows)


def write(out, rows, extra=()):
    """Write the report to out (a response). UTF-8 with a byte order mark so a spreadsheet reads Hebrew and Arabic; a Total row ends it, and `extra` rows (the company volunteer grants, BZ2) follow it."""
    out.write("﻿")
    writer = csv.writer(out)
    writer.writerow([_("Date"), _("Volunteer"), _("Volunteer day"), _("Minutes"), _("Hours")])
    for entry in rows:
        writer.writerow(
            [
                entry.worked_on.isoformat(),
                plain(entry.user.display_name or _("Volunteer")),
                plain(entry.event.title) if entry.event else "",
                entry.minutes,
                f"{entry.minutes / 60:.2f}",
            ]
        )
    minutes = total_minutes(rows)
    writer.writerow([_("Total"), "", "", minutes, f"{minutes / 60:.2f}"])
    writer.writerows(extra)
