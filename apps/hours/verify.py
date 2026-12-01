"""The organization's side: the verification queue, and one entry with its audit trail where a team member decides."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import report, services
from .models import HourEntry

VERDICTS = {"verify": "verified", "decline": "declined"}
FIRST_SCREEN = (
    8  # rows each list shows before "Show all"; a longer list keeps the first screen short
)


def _nonprofit(org):
    """Hours belong to nonprofits; a business has no such pages."""
    if org.kind != "nonprofit":
        raise Http404


@require_safe
@manage
def queue(request, org, mine):
    """Waiting hours (overdue first), then the latest decisions with who made each one."""
    _nonprofit(org)
    overdue, waiting = services.queue(org)
    decided = list(services.recently_decided(org))
    show_all = request.GET.get("all") == "1"
    shown = None if show_all else FIRST_SCREEN
    more = not show_all and any(len(rows) > FIRST_SCREEN for rows in (overdue, waiting, decided))
    context = {
        "org": org,
        "can_decide": services.may_decide(mine.role),
        "report_open": report.is_open(),
        "me": request.user,
        "overdue": overdue[:shown],
        "waiting": waiting[:shown],
        "decided": decided[:shown],
        "overdue_total": len(overdue),
        "waiting_total": len(waiting),
        "show_more": more,
        "totals": services.totals_for_org(org),
    }
    return render(request, "hours/queue.html", context)


@require_http_methods(["GET", "POST"])
@manage
def review(request, org, mine, pk):
    """One entry with its trail. POST `action=verify` or `action=decline` (with a note) decides it."""
    _nonprofit(org)
    entry = get_object_or_404(
        HourEntry.objects.select_related("user", "event", "decided_by", "checkin", "corrects"),
        pk=pk,
        org=org,
    )
    if request.method == "POST":
        if not services.may_decide(mine.role):
            raise PermissionDenied
        verdict = VERDICTS.get(request.POST.get("action", ""))
        try:
            if verdict is None:
                raise RuleError(_("Choose verify or decline."))
            services.decide(mine, entry, verdict, request.POST.get("note", ""))
        except RuleError as error:
            messages.error(request, str(error))
            return redirect("hours:review", org=org.slug, pk=entry.pk)
        messages.success(
            request,
            _("The hours are verified and now count.")
            if verdict == "verified"
            else _("The hours are declined. The volunteer sees your reason."),
        )
        return redirect("hours:queue", org=org.slug)
    context = {
        "org": org,
        "entry": entry,
        "trail": entry.trail.select_related("actor"),
        "can_decide": services.may_decide(mine.role),
        "is_mine": entry.user_id == request.user.pk,
    }
    return render(request, "hours/review.html", context)
