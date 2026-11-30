"""The pages of vouchers (D3): the member's voucher with its QR code and code, and the redeem page where a team member of the business checks a code and records it once. Every page answers 404 while `vouchers_enabled` in data/benefits.json is false."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.checkin import rotating
from apps.orgs import services as orgs

from . import voucher, wall
from .access import vouchers
from .models import Reservation


@vouchers
@require_safe
@login_required
@never_cache
def show(request, pk):
    """The member's own voucher: terms, use-by day, and a QR code and code for the cashier. Only the member's own units are found; a used or ended one says so and shows no code."""
    hold = get_object_or_404(
        Reservation.objects.select_related("offer__business"),
        pk=pk,
        member=request.user,
        state__in=("claimed", "redeemed", "expired", "returned"),
    )
    state = voucher.status(hold)
    token = voucher.make_token(hold) if state == "ready" else ""
    link = (
        request.build_absolute_uri(reverse("benefits:redeem_unit", args=[token])) if token else ""
    )
    context = {
        "hold": hold,
        "offer": hold.offer,
        "state": state,
        "token": token,
        "link": link,
        "qr": rotating.svg(link) if link else "",
        "card": wall.card(hold.offer, hold),
    }
    return render(request, "benefits/voucher.html", context)


@vouchers
@require_safe
@login_required
@never_cache
def redeem_find(request):
    """The cashier's page without a code: paste the code or the whole link, then check it."""
    code = voucher.token_in(request.GET.get("code", ""))
    if code:
        return redirect("benefits:redeem_unit", token=code)
    return render(request, "benefits/redeem.html", {"hold": None})


@vouchers
@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def redeem_unit(request, token):
    """Check a code and, for a team member of the business that gave it, record it as used. A person who is not on that team is told nothing about the offer. A second recording is refused by the engine."""
    hold = voucher.hold_for(token)
    if hold is None:
        return render(request, "benefits/redeem.html", {"hold": None, "bad": True}, status=400)
    team = orgs.role_of(request.user, hold.offer.business) is not None
    if request.method == "POST":
        done, why = voucher.redeem(request.user, hold)
        if done:
            messages.success(
                request, _("Recorded as used: %(title)s.") % {"title": hold.offer.title}
            )
            return redirect("benefits:redeem")
        messages.error(request, why)
        return redirect("benefits:redeem_unit", token=token)
    if not team:
        raise Http404
    now = timezone.now()
    context = {
        "hold": hold,
        "offer": hold.offer,
        "state": voucher.status(hold, now),
        "token": token,
        "own": hold.member_id == request.user.pk,
        "card": wall.card(hold.offer, hold),
    }
    return render(request, "benefits/redeem.html", context)
