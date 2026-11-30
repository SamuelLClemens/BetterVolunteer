"""The team's page for socials (slice SO3), one address for both kinds of organization: a business proposes, lists and cancels its socials (counts of people only, never fewer than 10); a nonprofit sees the proposals for its days and accepts or declines them. Answers 404 while the switch is off and for any other kind of organization."""

from datetime import datetime
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.measures import rules as measures
from apps.orgs import services as orgs
from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import config, hosting, replies
from .models import Social


def _starts_at(event, text):
    try:
        naive = datetime.strptime(text, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise RuleError(_("Enter the date and time of the social.")) from None
    return naive.replace(tzinfo=ZoneInfo(event.timezone))


def _create(request, org):
    days = {day.pk: day for day in hosting.pickable_days(org)}
    try:
        event_id = int(request.POST.get("day", ""))
        capacity = int(request.POST.get("capacity", ""))
    except ValueError:
        raise RuleError(_("Pick a day and give the size of the social.")) from None
    if event_id not in days:
        raise RuleError(_("Pick one of the days in the list."))
    hosting.create(
        request.user,
        org,
        event_id,
        starts_at=_starts_at(days[event_id], request.POST.get("starts_at", "")),
        place=request.POST.get("place", ""),
        capacity=capacity,
        perk=request.POST.get("perk", ""),
        alcohol=request.POST.get("alcohol") == "on",
    )
    return _("Sent to the nonprofit. It shows to the people of the day once they accept.")


def _act(request, org):
    """One POST: the button's value names the action. Returns the sentence for the team."""
    action, pk = request.POST.get("action", ""), request.POST.get("social", "")
    if not pk.isdigit() and action != "create":
        raise RuleError(_("Nothing to do."))
    if action == "create" and org.kind == "business":
        return _create(request, org)
    if action == "cancel" and org.kind == "business":
        hosting.cancel(request.user, org, int(pk))
        return _("The social is cancelled.")
    if action in ("accept", "decline") and org.kind == "nonprofit":
        hosting.decide(request.user, org, int(pk), action == "accept")
        return (
            _("Accepted. It shows to the people of the day.")
            if action == "accept"
            else _("Declined.")
        )
    raise RuleError(_("Nothing to do."))


def _rows(org):
    """Each social with the only numbers a business sees: the size limit and a count that hides under 10."""
    mine = (
        Social.objects.filter(org=org).select_related("event", "event__org").order_by("-starts_at")
    )
    return [(s, measures.count(replies.going_count(s))) for s in mine[:50]]


@require_http_methods(["GET", "POST"])
@manage
def page(request, org, mine):
    if not config.socials_enabled() or org.kind not in ("business", "nonprofit"):
        raise Http404
    if request.method == "POST":
        try:
            messages.success(request, _act(request, org))
        except RuleError as problem:
            messages.error(request, str(problem))
        return redirect("socials:manage", org=org.slug)
    business = org.kind == "business"
    context = {
        "org": org,
        "business": business,
        "can_act": orgs.may_edit(mine.role) if business else hosting.may_decide(request.user, org),
        "partner": hosting.partner(org),
        "low_high": config.capacity_range(),
        "alcohol_on": config.alcohol_enabled(),
        "perk_on": config.sponsored_enabled(),
        "perk_max": config.perk_max(),
        "place_max": config.place_max(),
    }
    if business:
        context["rows"] = _rows(org)
        context["days"] = (
            hosting.pickable_days(org) if context["can_act"] and context["partner"] else []
        )
    else:
        context["proposals"] = list(
            Social.objects.filter(event__org=org)
            .select_related("org", "event")
            .order_by("-state", "starts_at")[:50]
        )
    return render(request, "socials/manage.html", context)
