"""The page a buddy link opens (slice SO1): the day, and a button that takes the held place. It names nobody who shared it (item 202), is never cached or indexed, and changes nothing until the button is pressed (a message app may open a link to show a preview)."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.events import services as events
from apps.orgs.services import RuleError

from . import buddy, config
from .views import noindex


def _state(user, hold):
    """What the page tells this visitor about the held place."""
    if hold.state == "joined":
        return "taken"
    if not hold.is_live:
        return "lapsed"
    if user.is_authenticated and hold.sharer_id == user.pk:
        return "own"
    if user.is_authenticated and events.signed_up(user, hold.event):
        return "signed_up"
    return "open"


@require_http_methods(["GET", "POST"])
@never_cache
def claim(request, token):
    """Show the held place; a signed-in friend presses the button to take it."""
    if not config.buddy_enabled():
        raise Http404
    hold = buddy.find(token)
    if hold is None:
        return noindex(render(request, "crews/buddy.html", {"state": "missing"}, status=404))
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"{reverse('accounts:login')}?{urlencode({'next': request.path})}")
        try:
            day = buddy.claim(request.user, token)
        except RuleError as problem:
            messages.error(request, str(problem))
            return redirect(request.path)
        messages.success(request, _("The place is yours. You are signed up for this day."))
        return redirect(day)
    context = {
        "hold": hold,
        "event": hold.event,
        "state": _state(request.user, hold),
        "login_url": f"{reverse('accounts:login')}?{urlencode({'next': request.path})}",
    }
    return noindex(render(request, "crews/buddy.html", context))
