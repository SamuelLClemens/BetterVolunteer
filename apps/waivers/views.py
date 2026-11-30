"""The volunteer's waiver page (slice C14): read the current version of the waiver a day requires, type the full name and date, accept. Every page answers 404 while the switch is off."""

from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.events.models import Event
from apps.orgs.services import RuleError

from . import config, rules
from .models import Acceptance


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def accept(request, pk):
    if not config.enabled():
        raise Http404
    event = get_object_or_404(Event.objects.select_related("org"), pk=pk)
    waiver = rules.needed(event)
    if waiver is None or not event.org.is_approved:
        raise Http404
    done = Acceptance.objects.filter(user=request.user, waiver=waiver).first()
    error, typed = "", {}
    if request.method == "POST" and done is None:
        typed = {
            "name": request.POST.get("full_name", ""),
            "date": request.POST.get("typed_date", ""),
        }
        try:
            try:
                chosen = date.fromisoformat(typed["date"])
            except ValueError:
                chosen = None
            rules.accept(request.user, waiver, typed["name"], chosen)
        except RuleError as problem:
            error = str(problem)
        else:
            messages.success(
                request, _("Thank you. You accepted the waiver. Tap Join to take your place.")
            )
            return redirect(event)
    context = {
        "event": event,
        "waiver": waiver,
        "done": done,
        "error": error,
        "typed": typed,
        "today": timezone.now().date().isoformat(),
    }
    return render(request, "waivers/accept.html", context)
