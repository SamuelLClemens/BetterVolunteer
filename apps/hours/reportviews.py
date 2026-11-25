"""The report pages of a nonprofit's team (L8b): choose a date range, see its total, download the CSV. Owners, admins and coordinators only; on by default; BV_HOURS_REPORT=0 turns it off."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.company import grantlines
from apps.orgs.access import manage

from . import report, services
from .services import format_duration


def _ready(org, mine):
    if org.kind != "nonprofit" or not report.is_open():
        raise Http404
    if not services.may_decide(mine.role):
        raise PermissionDenied


def _range(request):
    """The chosen dates, else the last 30 days: ((first, last), error line)."""
    start, end = request.GET.get("start"), request.GET.get("end")
    if start is None and end is None:
        today = timezone.now().date()
        return (today - timedelta(days=29), today), None
    return report.span(start, end)


@require_safe
@manage
def page(request, org, mine):
    _ready(org, mine)
    chosen, error = _range(request)
    context = {"org": org, "error": error, "chosen": chosen}
    if chosen:
        rows = report.entries(org, *chosen)
        context |= {
            "count": len(rows),
            "length": format_duration(report.total_minutes(rows)) if rows else "",
            "start": chosen[0].isoformat(),
            "end": chosen[1].isoformat(),
            "grants": grantlines.lines(org, *chosen),  # BZ2: empty while the grant switch is off
        }
    return render(request, "hours/report.html", context)


@require_safe
@manage
def download(request, org, mine):
    _ready(org, mine)
    chosen, error = report.span(request.GET.get("start"), request.GET.get("end"))
    if error:
        raise Http404
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="hours-{org.slug}-{chosen[0]}-{chosen[1]}.csv"'
    )
    response["Cache-Control"] = "no-store"
    report.write(
        response,
        report.entries(org, *chosen),
        grantlines.csv_rows(grantlines.lines(org, *chosen)),
    )
    return response
