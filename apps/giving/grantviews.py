"""The member's pages of free items (BZ5): the list of free items and services at /rewards/free/ and its Claim. Both answer 404 while `grants_enabled` in data/giving.json or the benefit engine is off; the rules are `grant.status` and `grant.claim`."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.benefits import config as benefits
from apps.benefits import gate, wall
from apps.benefits.models import TAKEN, Offer, Reservation
from apps.core import markets

from . import config, grant


def switched(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (config.grants_enabled() and benefits.enabled()):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def sentence(reason):
    """The plain sentence for a refusal of the size step, else the benefit engine's own wording."""
    texts = {
        "pick_size": _("Pick a size first."),
        "size_gone": _("That size has all been claimed. Pick another."),
    }
    return texts.get(reason)


@switched
@require_safe
@login_required
@never_cache
def grants(request):
    """Every free item or service live in the member's country version, each with Claim, "Claimed", "Fully claimed" or one plain sentence why not."""
    now = timezone.now()
    st, cnt = gate.standing(request.user, now), gate.counts(request.user, now)
    offers = grant.listed(markets.of(request), now)
    mine = {
        row.offer_id: row
        for row in Reservation.objects.filter(
            member=request.user, offer__in=offers, state__in=TAKEN
        ).order_by("-pk")
    }
    rows = []
    for offer in offers:
        kind, detail = grant.status(request.user, offer, st, cnt, mine.get(offer.pk), now)
        rows.append(
            {
                "offer": offer, "kind": kind, "detail": detail,
                "why": wall.sentence(detail, offer) if kind == "no" else "",
            }
        )  # fmt: skip
    return render(request, "giving/grants.html", {"rows": rows})


@switched
@require_POST
@login_required
def claim(request, pk):
    offer = get_object_or_404(Offer.objects.select_related("business"), pk=pk, state="approved")
    unit, why = grant.claim(request.user, offer, request.POST.get("option", ""))
    if unit is None:
        text = sentence(why) or wall.sentence(why, offer)
        messages.error(request, text)
        return redirect("giving:grants")
    messages.success(request, wall.claimed(unit))
    return redirect(f"{reverse('rewards:mine')}#for-you")
