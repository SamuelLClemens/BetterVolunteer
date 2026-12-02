"""The member's pages of the benefit engine: the offers wall and Claim (G4), Donate and the answer to a nomination (G6). Each answers 404 while its switch in data/benefits.json is false; the rules are `gate.offers_for`, `gate.held_for`, `engine.claim_offer`, `pool.donate_offer` and `referral.respond`."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.core import markets
from apps.levels import services as levels

from . import config, engine, pool, referral, wall
from .access import pooled, switched
from .models import Nomination, Offer, Reservation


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
        "pool_on": config.pool_enabled(),
    }
    return render(request, "benefits/wall.html", context)


@switched
@require_POST
@login_required
def claim(request, pk):
    """Claim one unit: the unit already held for the member, else one is held and claimed in the same step. An offer that is not approved is not found unless the member holds a unit of it (a withdrawn offer's held unit stays theirs)."""
    offer = _offer_of(request, pk)
    if offer.claim_mode == "open":  # an open offer is claimed through its own form (the size, BZ5)
        messages.error(request, wall.refusal("use_form", offer))
        return redirect("benefits:wall")
    unit, why = engine.claim_offer(request.user, offer)
    if unit is None:
        messages.error(request, wall.refusal(why, offer))
        return redirect("benefits:wall")
    messages.success(request, wall.claimed(unit))
    return redirect(f"{reverse('rewards:mine')}#for-you")


def _offer_of(request, pk):
    held = Reservation.objects.filter(member=request.user).values("offer")
    return get_object_or_404(
        Offer.objects.select_related("business"), Q(state="approved") | Q(pk__in=held), pk=pk
    )


@pooled
@require_POST
@login_required
def donate(request, pk):
    """Donate one unit to the Community Pool instead of claiming it: the unit already held for the member, else one is held and donated in the same step."""
    offer = _offer_of(request, pk)
    unit, why = pool.donate_offer(request.user, offer)
    if unit is None:
        messages.error(request, wall.donate_refusal(why, offer))
        return redirect("benefits:wall")
    messages.success(request, wall.donated(unit))
    return redirect(f"{reverse('rewards:mine')}#donate")


@pooled
@require_POST
@login_required
def nomination(request, pk):
    """The member's answer to a nomination: accept it, decline it, or stop one they accepted. Only their own rows are found."""
    row = get_object_or_404(
        Nomination.objects.select_related("partner"), pk=pk, member=request.user
    )
    action = request.POST.get("action", "")
    try:
        row = referral.respond(request.user, row, action)
    except referral.Refused as error:
        messages.error(request, str(error))
    else:
        messages.success(request, wall.nomination_notice(row, action))
    return redirect(f"{reverse('rewards:mine')}#donate")
