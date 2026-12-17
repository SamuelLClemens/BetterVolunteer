"""The member's Rewards page (the Donate my benefits switch first, then every level's benefit, locked or unlocked for the signed-in person, with plain-link filters), the Claim or Donate choice for one level, the public Donate page and Perks near me, the public list and map of businesses that took the pledge."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csp import csp_override
from django.views.decorators.http import require_POST, require_safe

from apps.core import markets
from apps.events.views import map_csp
from apps.levels import services as levels

from . import choices, perkdata, pledges, services
from .catalog import base


@require_safe
@login_required
@never_cache
def mine(request):
    """Always the signed-in member's own view; a visitor is sent to log in and back here."""
    overview = services.overview(request.user, request.GET.get("show"), request.GET.get("page"))
    return render(
        request, "rewards/mine.html", {"overview": overview, "standing": overview.standing}
    )


def _back(anchor, page=0):
    query = f"?page={page}" if page else ""
    return redirect(f"{reverse('rewards:mine')}{query}#{anchor}")


@require_POST
@login_required
def switch(request):
    """Turn Donate my benefits on or off (a plain form, no JavaScript); back to the page where it is."""
    on = request.POST.get("on") == "1"
    choices.set_switch(request.user, on)
    messages.success(
        request,
        _("Donate my benefits is on. Thank you for passing your goodness on.")
        if on
        else _("Donate my benefits is off. You can turn it on again at any time."),
    )
    return _back("donate")


@require_POST
@login_required
def choose(request, level):
    """Save Claim or Donate for one unlocked level; a level not reached or an unknown answer saves nothing."""
    try:
        choices.choose(
            request.user,
            level,
            request.POST.get("choice", ""),
            levels.standing(request.user).minutes,
        )
    except choices.Refused:
        messages.error(request, _("That benefit is still locked, so there was nothing to save."))
        return _back("rewards")
    page = services.overview(request.user).page_for(level)  # back to the page that holds the card
    return _back(f"level-{level}", page)  # the card itself shows what was saved


@require_safe
def donate(request):
    """Open to everyone: what donating means today (benefits, for members) and what is not open yet (money)."""
    return render(request, "rewards/donate.html", {"base": base()})


@require_safe
@csp_override(map_csp())
def perks(request):
    """Businesses that took the pledge, by name, filtered by category and place; the map and "Closest to me" are the events page's, reading the same cards."""
    country = markets.of(request)  # the visitor's country version (slice L5a)
    context = {
        "found": pledges.search(request.GET, country),
        "categories": perkdata.categories(),
        "category": request.GET.get("category", ""),
        "place": request.GET.get("place", "").strip()[:80],
        "discount": base().discount_text,
        "map_style_url": settings.MAP_STYLE_URL,
    }
    return render(request, "rewards/perks.html", context)
