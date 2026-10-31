"""A volunteer's own entry with its whole trail (H3), and the two ways to change it: edit a waiting one in place, ask to correct a verified one."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.orgs.services import RuleError

from . import clock, edits
from .forms import LogForm
from .models import HourEntry

ENTRIES = HourEntry.objects.select_related("org", "event", "decided_by", "corrects")


def _own(request, pk):
    """The entry, only for the person who logged it: anyone else (staff and the nonprofit's team too) gets a 404."""
    return get_object_or_404(ENTRIES, pk=pk, user=request.user)


def _initial(entry):
    """The form starts from what the entry says now, on the 15-minute steps the form offers; hours logged by length only start at 09:00 with their length, for the person to set."""
    zone = ZoneInfo(entry.tz or clock.zone_for(entry.org, entry.event))
    begin = (
        entry.starts_at.astimezone(zone)
        if entry.starts_at
        else datetime.combine(entry.worked_on, time(9), tzinfo=zone)
    )
    begin = begin.replace(minute=begin.minute // clock.STEP * clock.STEP, second=0, microsecond=0)
    length = max(clock.STEP, entry.minutes // clock.STEP * clock.STEP)
    finish = (begin.astimezone(UTC) + timedelta(minutes=length)).astimezone(zone)
    return {
        "worked_on": entry.worked_on,
        "start": begin.strftime("%H:%M"),
        "end": finish.strftime("%H:%M"),
        "description": entry.description,
    }


@require_safe
@login_required
@never_cache
def detail(request, pk):
    """The entry, what happened to it step by step, the corrections made of it, and what the person may do with it now."""
    entry = _own(request, pk)
    corrections = list(entry.corrections.order_by("-created_at", "-id"))
    waiting = next((c for c in corrections if c.status == "pending"), None)
    context = {
        "me": request.user,
        "entry": entry,
        "trail": entry.trail.select_related("actor"),
        "corrections": corrections,
        "waiting": waiting,
        "can_edit": edits.can_edit(entry),
        "can_ask": entry.status == "verified" and waiting is None,
    }
    return render(request, "hours/detail.html", context)


def _change(request, entry, correcting):
    """One page for both changes: the log form filled with the entry's values."""
    allowed = entry.status == ("verified" if correcting else "pending")
    if not allowed or (not correcting and not edits.can_edit(entry)):
        messages.error(
            request,
            _("Only verified hours can be corrected.")
            if correcting
            else _("Only hours that are still waiting can be edited."),
        )
        return redirect("hours:detail", pk=entry.pk)
    form = LogForm(
        request.POST or None,
        event=entry.event,
        org=entry.org,
        initial=_initial(entry),
        today=None if correcting else edits.basis(entry),
    )
    if request.method == "POST" and form.is_valid():
        run = edits.ask_to_correct if correcting else edits.edit
        try:
            done = run(
                request.user,
                entry,
                form.cleaned_data["worked_on"],
                form.cleaned_data["minutes"],
                form.cleaned_data["description"],
                form.cleaned_data["window"],
            )
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(
                request,
                _(
                    "Your correction is waiting for the team. These hours keep counting until it is verified."
                )
                if correcting
                else _("Your hours are changed. The old values stay in the history."),
            )
            return redirect("hours:detail", pk=done.pk)
    return render(
        request, "hours/change.html", {"entry": entry, "form": form, "correcting": correcting}
    )


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def edit(request, pk):
    """Change a waiting entry in place."""
    return _change(request, _own(request, pk), correcting=False)


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def correct(request, pk):
    """Ask the team to replace a verified entry with new values."""
    return _change(request, _own(request, pk), correcting=True)
