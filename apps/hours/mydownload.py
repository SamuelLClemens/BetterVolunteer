"""A volunteer's own hours as a CSV (slice C16): verified hours only, all of them or a range of dates, in a UTF-8 file with a byte order mark so Hebrew and Arabic survive in a spreadsheet. It reads and never writes, shows only the signed-in person's rows, and makes a cell that could run as a formula plain text."""

import csv

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from . import report
from .models import HourEntry


def rows_for(user, first=None, last=None):
    """The person's verified hours, oldest first (a corrected entry is not verified, so it is not counted twice)."""
    found = HourEntry.objects.filter(user=user, status="verified").select_related("org", "event")
    if first:
        found = found.filter(worked_on__gte=first)
    if last:
        found = found.filter(worked_on__lte=last)
    return list(found.order_by("worked_on", "id"))


def write(out, rows):
    out.write("﻿")
    writer = csv.writer(out)
    writer.writerow([_("Date"), _("Nonprofit"), _("Volunteer day"), _("Minutes"), _("Hours")])
    for entry in rows:
        writer.writerow(
            [
                entry.worked_on.isoformat(),
                report.plain(entry.org.name),
                report.plain(entry.event.title) if entry.event else "",
                entry.minutes,
                f"{entry.minutes / 60:.2f}",
            ]
        )
    minutes = report.total_minutes(rows)
    writer.writerow([_("Total"), "", "", minutes, f"{minutes / 60:.2f}"])


@login_required
@never_cache
@require_safe
def download(request):
    start, end = request.GET.get("start"), request.GET.get("end")
    first = last = None
    if start or end:
        chosen, error = report.span(start, end)
        if error:
            raise Http404
        first, last = chosen
    rows = rows_for(request.user, first, last)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="my-hours.csv"'
    write(response, rows)
    return response
