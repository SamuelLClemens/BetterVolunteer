"""Volunteer check-in pages: check in and out of a day (POST only), the screen that asks before the first location use, the open page's position readings (POST only), and the page behind the venue's rotating code."""

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.events import services as days
from apps.hours.services import format_duration
from apps.orgs.services import RuleError

from . import consent, rotating, services, watch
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
    if (
        request.POST.get("agree") == "1"
    ):  # the consent screen's button: the person agreed to the wording shown
        consent.give(request.user)
    reading = consent.usable(request.user, PositionForm(request.POST).reading())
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
    reading = consent.usable(request.user, PositionForm(request.POST).reading())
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
def consent_screen(request, pk):
    """The screen before the first location use: what is read, what is kept, and two ways on (check in with location, or without it). A person who already agreed, or cannot check in now, goes back to the day."""
    event = days.find(request.user, pk)
    if event is None:
        return redirect("events:list")
    if not request.user.is_authenticated:
        return _sign_in_first(event)
    if consent.has(request.user) or services.state_for(request.user, event).kind != "ready":
        return redirect(event)
    return render(
        request, "checkin/consent.html", {"event": event, "token": request.GET.get("token", "")}
    )


@require_POST
@never_cache
def position_reading(request, pk):
    """One position reading from the open day's page: compared with the venue and dropped, nothing returned. Without consent no position is accepted."""
    if not request.user.is_authenticated:
        return HttpResponse(status=401)
    event = days.find(request.user, pk)
    if event is None or not consent.has(request.user):
        return HttpResponse(status=403)
    try:
        watch.record(request.user, event, PositionForm(request.POST).reading())
    except RuleError:
        return HttpResponse(status=409)
    return HttpResponse(status=204)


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
