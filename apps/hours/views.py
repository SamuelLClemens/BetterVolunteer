"""A volunteer's own hours: totals and entries, logging hours (by hand or for a day joined) and withdrawing waiting ones."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.events.models import Event
from apps.orgs.services import RuleError

from . import selfreport, services
from .forms import LogForm
from .models import HourEntry

SHOWN = 100


@require_safe
@login_required
@never_cache
def mine(request):
    """Totals first, then days waiting for hours, then every entry grouped by what happened to it."""
    entries = list(services.of_user(request.user)[:SHOWN])
    groups = {
        "pending": [e for e in entries if e.status == "pending"],
        "verified": [e for e in entries if e.status == "verified"],
        "other": [e for e in entries if e.status in ("declined", "withdrawn")],
    }
    context = {
        "totals": services.totals_for_user(request.user),
        "to_log": services.days_to_log(request.user),
        "noted": selfreport.of_user(request.user),
        "entries": entries,
        **groups,
    }
    return render(request, "hours/mine.html", context)


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def new(request):
    """Log hours; `?day=<id>` fixes the organization and date to a volunteer day the person joined."""
    event = None
    day = request.GET.get("day") or request.POST.get("day")
    if day:
        event = get_object_or_404(
            Event.objects.select_related("org"),
            pk=day if day.isdigit() else 0,
            signups__user=request.user,
        )
    form = LogForm(request.POST or None, event=event)
    if request.method == "POST" and form.is_valid():
        try:
            services.log(
                request.user,
                form.organization(),
                form.cleaned_data["worked_on"],
                form.cleaned_data["minutes"],
                form.cleaned_data["description"],
                event,
            )
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(
                request, _("Your hours are logged. They count once the organization verifies them.")
            )
            return redirect("hours:mine")
    return render(request, "hours/new.html", {"form": form, "event": event})


@require_POST
@login_required
def withdraw(request, pk):
    entry = get_object_or_404(HourEntry, pk=pk, user=request.user)
    try:
        services.withdraw(request.user, entry)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Your hours are withdrawn."))
    return redirect("hours:mine")
