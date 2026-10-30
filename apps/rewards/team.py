"""The business's pages (G3): the pledge screen, where an owner or admin takes, changes or ends the 5% pledge, and Scan, where any team member checks a member's card and records the discount."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.levels import services as levels
from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import pledges, scan
from .catalog import base
from .forms import PledgeForm


def _business(org):
    if org.kind != "business":
        raise Http404  # nonprofits have no pledge and nothing to scan


@require_http_methods(["GET", "POST"])
@manage
def offers(request, org, mine):
    """Your pledge: the terms and one form to take it; once taken, the shop details, Scan and a way to end it. Owners and admins act, the rest of the team reads."""
    _business(org)
    pledge = pledges.current(org)
    live = pledge is not None and pledge.live
    can_act = pledges.may_pledge(request.user, org)
    form = (
        PledgeForm(request.POST or None, needs_accept=not live, pledge=pledge if live else None)
        if can_act
        else None
    )
    if request.method == "POST":
        if not can_act:
            raise PermissionDenied
        try:
            if request.POST.get("action") == "end":
                pledges.end(request.user, org)
                messages.success(
                    request, _("Your pledge has ended. You no longer show on Perks near me.")
                )
                return redirect("rewards:offers", org=org.slug)
            if form.is_valid():
                pledges.take(request.user, org, **form.details())
                messages.success(
                    request,
                    _("Saved. Active members now get the discount at your business.")
                    if live
                    else _("You have taken the pledge. Thank you."),
                )
                return redirect("rewards:offers", org=org.slug)
        except RuleError as error:
            messages.error(request, str(error))
    context = {
        "org": org,
        "pledge": pledge,
        "live": live,
        "form": form,
        "discount": base().discount_text,
        "active_hours": levels.ACTIVE_HOURS,
        "active_days": levels.ACTIVE_WINDOW_DAYS,
    }
    return render(request, "rewards/offers.html", context)


@require_http_methods(["GET", "POST"])
@manage
def scan_page(request, org, mine):
    """Scan: paste or open a member card, see Active or not, and record the discount with an optional total. Every team member may; the page lists what was recorded, never who."""
    _business(org)
    pledge = scan.open_pledge(org)
    code = (request.POST if request.method == "POST" else request.GET).get("code", "")
    error = None
    if request.method == "POST" and pledge is not None:
        try:
            done = scan.record(request.user, org, code, request.POST.get("amount", ""))
        except RuleError as problem:
            error = str(problem)
        else:
            messages.success(
                request, _("Recorded: %(percent)s%% off.") % {"percent": done.discount_percent}
            )
            return redirect("rewards:scan", org=org.slug)
    result = scan.verdict(request.user, code) if code and pledge is not None else None
    context = {
        "org": org,
        "pledge": pledge,
        "code": scan.token_in(code),
        "verdict": result,
        "refusal": scan.refusal(result.reason) if result and not result.ok else "",
        "error": error,
        "amount": request.POST.get("amount", ""),
        "recent": scan.recent(org) if pledge is not None else [],
        "waiting": org.status != "approved",
    }
    return render(request, "rewards/scan.html", context)
