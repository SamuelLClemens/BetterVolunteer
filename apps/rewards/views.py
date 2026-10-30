"""The member's Rewards page (every benefit tier, locked or unlocked for the signed-in person, with plain-link filters) and Perks near me, the public list and map of businesses that took the pledge."""

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.csp import csp_override
from django.views.decorators.http import require_safe

from apps.events.views import map_csp

from . import perkdata, pledges, services
from .catalog import base


@require_safe
@login_required
@never_cache
def mine(request):
    """Always the signed-in member's own view; a visitor is sent to log in and back here."""
    overview = services.overview(request.user, request.GET.get("show"))
    return render(
        request, "rewards/mine.html", {"overview": overview, "standing": overview.standing}
    )


@require_safe
@csp_override(map_csp())
def perks(request):
    """Businesses that took the pledge, by name, filtered by category and place; the map and "Closest to me" are the events page's, reading the same cards."""
    context = {
        "found": pledges.search(request.GET),
        "categories": perkdata.categories(),
        "category": request.GET.get("category", ""),
        "place": request.GET.get("place", "").strip()[:80],
        "discount": base().discount_text,
        "map_style_url": settings.MAP_STYLE_URL,
    }
    return render(request, "rewards/perks.html", context)
