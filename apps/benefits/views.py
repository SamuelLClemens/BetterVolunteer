"""The member's pages of the benefit engine (G4): the offers wall and Claim. Both answer 404 while `enabled` in data/benefits.json is false; the rules are `gate.offers_for`, `gate.held_for` and `engine.claim_offer`."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.core import markets
from apps.levels import services as levels

from . import engine, wall
from .access import switched
from .models import Offer, Reservation


@switched
@require_safe
@login_required
@never_cache
def offers_wall(request):
    """The member's own wall: units held for them first, then the offers of their country version that they may claim now."""
    context = {
        "wall": wall.wall(request.user, markets.of(request)),
        "active_hours": levels.ACTIVE_HOURS,
        "active_days": levels.ACTIVE_WINDOW_DAYS,
    }
    return render(request, "benefits/wall.html", context)


@switched
@require_POST
@login_required
def claim(request, pk):
    """Claim one unit: the unit already held for the member, else one is held and claimed in the same step. An offer that is not approved is not found unless the member holds a unit of it (a withdrawn offer's held unit stays theirs)."""
    held = Reservation.objects.filter(member=request.user).values("offer")
    offer = get_object_or_404(
        Offer.objects.select_related("business"), Q(state="approved") | Q(pk__in=held), pk=pk
    )
    unit, why = engine.claim_offer(request.user, offer)
    if unit is None:
        messages.error(request, wall.refusal(why, offer))
        return redirect("benefits:wall")
    messages.success(request, wall.claimed(unit))
    return redirect(f"{reverse('rewards:mine')}#for-you")
