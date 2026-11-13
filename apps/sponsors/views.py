"""Sponsors pages: the public plans page (the founding-partner offer until a price exists, then the four plans; its URL is listed with the other public pages), the POST that records a business owner's choice, and the ad-free membership page and its payment start (S1, OFF in data/revenue.json)."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST, require_safe

from apps.orgs import services as orgs
from apps.pages import offer

from . import adfree as adfree_rules
from . import catalog, config, services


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


@require_safe
@login_required
def adfree(request):
    """The ad-free membership page (slice S1). A 404 while adfree_enabled is false in data/revenue.json."""
    if not config.switches().adfree_enabled:
        raise Http404
    price = catalog.ad_free_fee()
    fee_text = ""
    if price is not None:
        fee_text = (
            _("Fee: %(amount)s %(currency)s a month.")
            if price.period == "month"
            else _("Fee: %(amount)s %(currency)s a year.")
        ) % {"amount": price.amount_text, "currency": price.currency}
    context = {
        "active": adfree_rules.is_ad_free(request.user),
        "fee_text": fee_text,
        "can_pay": adfree_rules.can_start(),
    }
    return render(request, "sponsors/adfree.html", context)


@require_POST
@login_required
def adfree_start(request):
    """Open the fee at the payment provider and send the member to its page. Refused, with a note, while the switch, the price or a provider is missing."""
    if not config.switches().adfree_enabled:
        raise Http404
    try:
        url = adfree_rules.start_fee(
            request.user, request.build_absolute_uri(reverse("sponsors:adfree"))
        )
    except adfree_rules.RuleError as error:
        messages.error(request, str(error))
        return redirect("sponsors:adfree")
    return redirect(url)
