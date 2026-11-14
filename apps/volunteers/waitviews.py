"""The waiting-list pages of a full day (NP2): join or leave the list, and the one-tap "I cannot come" page that the confirmation notice opens."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.events import services as days
from apps.events.models import Event, SignUp
from apps.orgs.services import RuleError

from . import tokens, waiting

WAIT_MESSAGES = {
    "waiting": lambda: _(
        "This day is full, so you are on its waiting list. If a place opens you are signed up at once and told."
    ),
    "joined": lambda: _("You are already signed up for this day."),
}


def _day_or_404(request, pk):
    event = days.find(request.user, pk)
    if event is None:
        raise Http404
    return event


def _log_in(event):
    return redirect(f"{reverse('accounts:login')}?{urlencode({'next': event.get_absolute_url()})}")


@require_POST
def wait(request, pk):
    """Join the waiting list of a full day; a visitor is sent to log in and returns to the day's page."""
    event = _day_or_404(request, pk)
    if not request.user.is_authenticated:
        return _log_in(event)
    try:
        result = waiting.wait(request.user, event)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, WAIT_MESSAGES[result]())
    return redirect(event)


@require_POST
def unwait(request, pk):
    event = _day_or_404(request, pk)
    if not request.user.is_authenticated:
        return _log_in(event)
    waiting.unwait(request.user, event)
    messages.success(request, _("You left the waiting list."))
    return redirect(event)


@require_http_methods(["GET", "POST"])
@never_cache
def cannot(request, pk, token):
    """One button frees the place. The signed link names the person and the day and is the proof of who asks, so no sign-in is needed; a GET only shows the page."""
    named = tokens.read(token)
    event = Event.objects.select_related("org").filter(pk=pk).first()
    user = None
    if named and named[1] == pk:
        user = get_user_model().objects.filter(pk=named[0], is_active=True).first()
    if event is None or user is None:
        return render(request, "volunteers/cannot.html", {"state": "invalid"})
    context = {"event": event, "state": "ask", "token": token}
    if not SignUp.objects.filter(user=user, event=event).exists():
        context["state"] = "gone"
    elif request.method == "POST":
        try:
            days.leave(user, event)
        except RuleError:
            context["state"] = "started"
        else:
            context["state"] = "freed"
    return render(request, "volunteers/cannot.html", context)
