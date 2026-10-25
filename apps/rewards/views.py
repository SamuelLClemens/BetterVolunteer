"""The member's Rewards page: every benefit tier, locked or unlocked for the signed-in person, with plain-link filters."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from . import services


@require_safe
@login_required
@never_cache
def mine(request):
    """Always the signed-in member's own view; a visitor is sent to log in and back here."""
    overview = services.overview(request.user, request.GET.get("show"))
    return render(
        request, "rewards/mine.html", {"overview": overview, "standing": overview.standing}
    )
