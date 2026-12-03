"""The member's page of prize draws (BZ9) at /rewards/draws/: open draws of the member's country with Enter or Leave, a prize drawn for them with Accept or Decline, and finished draws with their published seed. Every page answers 404 while `winners_enabled` in data/giving.json or the benefit engine is off; the rules are in `draw.py`."""

from datetime import timedelta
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
from apps.benefits import wall
from apps.core import markets

from . import config, draw
from .draw_models import Draw, DrawResult


def switched(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (config.winners_enabled() and benefits.enabled()):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def sentence(reason, found=None):
    """The plain sentence for a refused entry or answer; the benefit engine's wording for the rest."""
    texts = {
        "closed": _("This draw is not taking entries."),
        "staff": _("Better Volunteer staff do not enter draws."),
        "minor": _("Draws are not open to members under 18."),
        "no_tier": _("Draws open to members from the first fruit level."),
        "cash_cap": _("This gift card is more than a member's yearly limit for gift cards."),
        "expired": _("The time to answer has passed."),
        "not_yours": _("This prize was not drawn for you."),
        "off": _("Draws are closed at the moment."),
    }
    offer = draw.shape(found.pledge) if found is not None else None
    return texts.get(reason) or wall.sentence(reason, offer)


def _of_market(request):
    return Draw.objects.select_related("pledge__organization").filter(
        pledge__organization__country=markets.of(request)
    )


@switched
@require_safe
@login_required
@never_cache
def draws(request):
    """Every open draw of the member's country, the member's own prize to answer, and draws finished in the last 60 days."""
    now, user = timezone.now(), request.user
    found = _of_market(request)
    entered = set(user.draw_entries.values_list("draw_id", flat=True))
    rows = []
    for item in found.filter(state="open", opens_at__lte=now, closes_at__gt=now):
        why = "" if item.pk in entered else draw.entry_refusal(user, item, now)
        rows.append(
            {
                "draw": item, "entered": item.pk in entered, "count": draw.entries_shown(item),
                "why": sentence(why, item) if why else "",
            }
        )  # fmt: skip
    since = now - timedelta(days=60)
    done = found.filter(drawn_at__gte=since).exclude(state__in=("open", "cancelled"))
    offered = DrawResult.objects.filter(
        member=user, state="offered", expires_at__gt=now
    ).select_related("draw__pledge__organization")
    context = {
        "rows": rows,
        "done": done.order_by("-drawn_at"),
        "offered": offered,
        "method": draw.METHOD,
        "accept_days": config.settings().draw_accept_days,
    }
    return render(request, "giving/draws.html", context)


def _open_draw(pk):
    return get_object_or_404(Draw.objects.select_related("pledge__organization"), pk=pk)


@switched
@require_POST
@login_required
def enter(request, pk):
    found = _open_draw(pk)
    done, why = draw.enter(request.user, found)
    if done:
        messages.success(request, _("You are in the draw. One entry each, the same for everyone."))
    else:
        messages.error(request, sentence(why, found))
    return redirect("giving:draws")


@switched
@require_POST
@login_required
def leave(request, pk):
    if draw.leave(request.user, _open_draw(pk)):
        messages.success(request, _("You left the draw."))
    return redirect("giving:draws")


@switched
@require_POST
@login_required
def answer(request, pk):
    result = get_object_or_404(DrawResult.objects.select_related("draw__pledge"), pk=pk)
    accept = request.POST.get("answer") == "accept"
    done, why = draw.respond(request.user, result, accept)
    if not done:
        messages.error(request, sentence(why, result.draw))
        return redirect("giving:draws")
    if not accept:
        messages.success(request, _("You declined the prize. It passes to the next member drawn."))
        return redirect("giving:draws")
    messages.success(request, _("You accepted the prize. Your voucher is under Rewards."))
    return redirect(f"{reverse('rewards:mine')}#for-you")
