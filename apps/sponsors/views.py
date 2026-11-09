"""Sponsors pages: the public plans page (the founding-partner offer until a price exists, then the four plans; its URL is listed with the other public pages) and the POST that records a business owner's choice."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST, require_safe

from apps.orgs import services as orgs
from apps.pages import offer

from . import catalog, services


@require_safe
def plans(request):
    """Until the founder sets a price the page shows the founding-partner offer (slice L6a); once a plan has one it shows the four plans for everyone, with the choose buttons only for the owner of a business (`?org=<slug>` picks one of several)."""
    seen = services.viewer(request.user, request.GET.get("org", ""))
    tiers = catalog.prices_exist()
    context = {
        "tiers": tiers,
        "plans": catalog.all_plans() if tiers else (),
        "viewer": seen,
        "launch_notice": catalog.launch_notice(),
        "partner": settings.INVITE_ONLY and not request.user.is_authenticated,
        **offer.terms(),
    }
    return render(request, "sponsors/plans.html", context)


@require_POST
def choose(request):
    """Record the plan the signed-in owner picked for one of their businesses, then return to the plans page with a note."""
    if not request.user.is_authenticated:
        return redirect_to_login(reverse("pages:plans"))
    mine = orgs.membership_by_slug(request.user, request.POST.get("org", ""))
    key = request.POST.get("plan", "")
    try:
        if mine is None:
            raise orgs.RuleError(_("Only the owner of a business can choose its plan."))
        changed = services.choose(request.user, mine.org, key)
    except orgs.RuleError as error:
        messages.error(request, str(error))
    else:
        name = catalog.get(key).name
        if changed:
            messages.success(request, _("Your plan is now %(name)s.") % {"name": name})
        else:
            messages.info(request, _("Your plan is already %(name)s.") % {"name": name})
    target = reverse("pages:plans")
    if mine is not None:
        target += "?" + urlencode({"org": mine.org.slug})
    return redirect(target)
