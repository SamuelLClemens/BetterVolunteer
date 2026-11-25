"""The pages a colleague uses (slice BZ2): ask to join a business's volunteering team by work email, confirm the emailed link, and their own page, where they choose whether their verified hours count and may leave. Each answers 404 while the feature is off."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.orgs import services as orgs
from apps.orgs.models import Organization

from . import config, counts, domains, grants, own, report, team, teamdays
from . import join as joining


def _business(slug):
    return get_object_or_404(Organization, slug=slug, kind="business", status="approved")


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def join(request, org):
    """Ask for a link to be sent to a work address."""
    if not config.settings().join_enabled:
        raise Http404
    business = _business(org)
    place = team.place_of(request.user)
    if place is not None and place.business_id == business.pk:
        return redirect("company:mine", org=business.slug)
    error, sent = "", False
    if request.method == "POST":
        try:
            joining.ask(request.user, business, request.POST.get("address"))
        except orgs.RuleError as problem:
            error = str(problem)
        else:
            sent = True
    context = {
        "org": business,
        "domains": domains.checked(business),
        "blocked": joining.refusal(request.user, business),
        "error": error,
        "sent": sent,
    }
    return render(request, "company/join.html", context)


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def confirm(request, org, token):
    """The page an emailed link opens: opening it changes nothing (mail scanners open links); pressing the button joins."""
    if not config.settings().join_enabled:
        raise Http404
    business = _business(org)
    try:
        joining.read(token, business, request.user)
        if request.method == "POST":
            joining.confirm(request.user, business, token)
    except orgs.RuleError as problem:
        return render(request, "company/confirm.html", {"org": business, "error": str(problem)})
    if request.method == "POST":
        messages.success(
            request,
            _(
                "You joined the team. Nothing is shared yet: choose below whether your verified hours count."
            ),
        )
        return redirect("company:mine", org=business.slug)
    return render(request, "company/confirm.html", {"org": business, "error": ""})


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def mine(request, org):
    """A colleague's own page: whether their hours count, their own figures, the team's days and challenges, and Leave."""
    current = config.settings()
    if not current.any_on:
        raise Http404
    business = _business(org)
    place = team.place_of(request.user)
    if place is None or place.business_id != business.pk:
        raise Http404
    if request.method == "POST":
        if request.POST.get("action") == "leave":
            team.leave(request.user)
            messages.success(request, _("You left the team. Nothing about you is kept with it."))
            return redirect("orgs:page", org=business.slug)
        team.set_counting(place, request.POST.get("counting") == "on")
        messages.success(
            request,
            _("Your hours now count in the team's figures.")
            if place.counting_since
            else _("Your hours no longer count. Nothing of yours shows in the team's figures."),
        )
        return redirect("company:mine", org=business.slug)
    live = grants.current(business) if current.grants_enabled else None
    context = {
        "org": business,
        "place": place,
        "mine": own.summary(place),
        "live": live,
        "rate": grants.rate_text(live) if live else "",
        "days": teamdays.upcoming_accepted(business) if current.team_days_enabled else [],
        "goals": report.goal_rows(counts.goals(business, timezone.localdate()))
        if current.team_enabled
        else (),
        "show_count": current.team_enabled or current.grants_enabled,
    }
    return render(request, "company/mine.html", context)
