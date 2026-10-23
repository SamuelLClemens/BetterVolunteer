"""Volunteer check-in pages: check in and out of a day (POST only), and the page behind the venue's rotating code."""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.events import services as days
from apps.hours.services import format_duration
from apps.orgs.services import RuleError

from . import rotating, services
from .forms import PositionForm


def _sign_in_first(event):
    """A visitor is sent to log in and returns to the day's page, where check-in is one tap."""
    return redirect(f"{reverse('accounts:login')}?{urlencode({'next': event.get_absolute_url()})}")


def _settled(mine):
    """What to tell a person whose check-out just ended their check-in."""
    if mine.outcome == "verified":
        text = _("You checked out. Your %(time)s are verified and now count.")
        return messages.SUCCESS, text % {"time": format_duration(mine.entry.minutes)}
    if mine.outcome == "review":
        reasons = ", ".join(str(label) for label in mine.flag_labels)
        text = _("You checked out. Your %(time)s are waiting for the team to review (%(why)s).")
        return messages.INFO, text % {"time": format_duration(mine.entry.minutes), "why": reasons}
    return messages.WARNING, _("You checked out. %(why)s") % {"why": mine.note}


@require_POST
@never_cache
def check_in(request, pk):
    """Check in to a day. The posted position (if any) is compared with the venue here and then dropped."""
    event = days.find(request.user, pk)
    if event is None:
        return redirect("events:list")
    if not request.user.is_authenticated:
        return _sign_in_first(event)
    reading = PositionForm(request.POST).reading()
    try:
        services.check_in(request.user, event, reading, request.POST.get("token", ""))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("You are checked in. Check out when you leave."))
    return redirect(event)


@require_POST
@never_cache
def check_out(request, pk):
    """Check out of a day: hours are verified at once when nothing was flagged, otherwise the team reviews them."""
    event = days.find(request.user, pk)
    if event is None:
        return redirect("events:list")
    if not request.user.is_authenticated:
        return _sign_in_first(event)
    reading = PositionForm(request.POST).reading()
    try:
        mine = services.check_out(request.user, event, reading, request.POST.get("token", ""))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        level, text = _settled(mine)
        messages.add_message(request, level, text)
    return redirect(event)


@require_safe
@never_cache
def qr(request, token):
    """Where a scanned code lands: the day it belongs to with check-in one tap away (log in first when needed)."""
    pk = rotating.event_pk(token)
    event = days.find(request.user, pk) if pk else None
    if event is None:
        return render(request, "checkin/qr.html", {"expired": True}, status=410)
    here = event.get_absolute_url()
    context = {
        "event": event,
        "token": token,
        "state": services.state_for(request.user, event) if request.user.is_authenticated else None,
        "login_url": f"{reverse('accounts:login')}?{urlencode({'next': here})}",
    }
    return render(request, "checkin/qr.html", context)
