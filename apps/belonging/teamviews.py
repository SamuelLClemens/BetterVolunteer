"""The team's page for what a finished day came to (SO2): one number and what it counts. Members of the nonprofit reach it, only owners, admins and coordinators change it, and any other organisation's address answers 404 like every manage page."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.events import services as events
from apps.events.models import Event
from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import config, outcomes
from .models import DayOutcome


@require_http_methods(["GET", "POST"])
@manage
def outcome(request, org, mine, pk):
    """Add, change or take away the number a day came to."""
    if not config.recaps_enabled() or not events.runs_days(org):
        raise Http404
    event = get_object_or_404(Event, pk=pk, org=org)
    can_edit = events.may_run_days(mine.role)
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        try:
            if "remove" in request.POST:
                outcomes.remove(mine.role, org, event)
                messages.success(request, _("The number was taken away."))
            else:
                outcomes.record(
                    request.user,
                    mine.role,
                    org,
                    event,
                    request.POST.get("count"),
                    request.POST.get("what"),
                )
                messages.success(request, _("Saved. Volunteers see it in their recap."))
        except RuleError as problem:
            messages.error(request, str(problem))
        return redirect("belonging:outcome", org=org.slug, pk=event.pk)
    context = {
        "org": org,
        "event": event,
        "outcome": DayOutcome.objects.filter(event=event).first(),
        "can_edit": can_edit,
        "ended": event.has_ended,
        "count_max": config.outcome_count_max(),
        "label_max": config.outcome_label_max(),
    }
    return render(request, "belonging/outcome.html", context)
