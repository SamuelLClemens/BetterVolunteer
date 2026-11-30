"""The table screen (P2): a team member's phone or tablet at the entrance lists the day's volunteers by display name, checks them in and out, takes a typed or scanned card, and signs up a person who has no phone."""

from django.contrib import messages
from django.contrib.auth import logout
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.accounts import assisted
from apps.core import paper
from apps.events import services as days
from apps.events.models import Event
from apps.hours.services import RuleError, may_decide
from apps.orgs.access import manage

from . import services, team

FLAG = "kiosk"  # the session key that marks a device as a table screen
EXEMPT = ("/static/", "/health", "/media/", "/favicon")


class KioskLockMiddleware:
    """A session marked as a table screen may only use the table screen: any other page signs it out and goes to Log in, so a shared device never shows one team member's account."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        session = getattr(request, "session", None)
        if session is not None and session.get(FLAG):
            path = request.path
            allowed = "/kiosk/" in path or path.startswith(EXEMPT)
            if not allowed:
                logout(request)  # flushes the session, flag included
                return HttpResponseRedirect(reverse("account_login"))
        return self.get_response(request)


def _display(user):
    return user.display_name or _("Volunteer")


def _rows(event):
    here = {row.user_id: row for row in event.checkins.all()}
    rows = []
    for signup in event.signups.select_related("user").order_by("user__display_name", "id"):
        row = here.get(signup.user_id)
        state = "new" if row is None else ("here" if row.is_open else "left")
        rows.append({"signup": signup, "name": _display(signup.user), "state": state})
    return rows


def _context(org, event, request):
    now = timezone.now()
    return {
        "org": org,
        "event": event,
        "rows": _rows(event),
        "open": event.starts_at - services.EARLY <= now <= event.ends_at + services.LATE,
        "assisted_on": paper.settings().assisted_enabled,
        "consent": assisted.consent_text(),
    }


def _act(request, mine, event):
    """Run the one action a form asked for; return the message to show."""
    action = request.POST.get("action", "")
    if action in ("in", "out"):
        signup = get_object_or_404(
            event.signups.select_related("user"), pk=request.POST.get("signup")
        )
        volunteer = signup.user
    elif action in ("in_card", "out_card"):
        volunteer = team.volunteer_for(request.POST.get("card", ""))
        action = action.removesuffix("_card")
    elif action == "add":
        name = request.POST.get("name", "")
        if request.POST.get("consent") != "yes":
            raise RuleError(
                _("Read the consent aloud and tick the box before signing a person up.")
            )
        user = assisted.create(mine, event, name)
        team.check_in(mine, event, user)
        return _("%(name)s is signed up and checked in.") % {"name": _display(user)}
    else:
        raise RuleError(_("Choose what to do."))
    if action == "in":
        team.check_in(mine, event, volunteer)
        return _("%(name)s is checked in.") % {"name": _display(volunteer)}
    row = team.check_out(mine, event, volunteer)
    done = _("%(name)s is checked out.") % {"name": _display(volunteer)}
    if row.outcome == "no_hours":
        done = f"{done} {row.note}"
    return done


@require_http_methods(["GET", "POST"])
@manage
def screen(request, org, mine, pk):
    """The table screen of one volunteer day. Every deciding role of the nonprofit may use it."""
    if not days.runs_days(org) or not paper.settings().team_scan_enabled:
        raise Http404
    if not may_decide(mine.role):
        raise Http404
    event = get_object_or_404(Event.objects.select_related("org"), pk=pk, org=org)
    request.session[FLAG] = True
    if request.method == "POST":
        try:
            messages.success(request, _act(request, mine, event))
        except RuleError as error:
            messages.error(request, str(error))
        return redirect(request.path)
    response = render(request, "checkin/kiosk.html", _context(org, event, request))
    response["Permissions-Policy"] = "camera=(self), geolocation=()"
    return response


@require_http_methods(["POST"])
@manage
def leave(request, org, mine, pk):
    """Leave the table screen: the device is an ordinary signed-in session again."""
    request.session.pop(FLAG, None)
    return redirect("events:edit", org=org.slug, pk=pk)
