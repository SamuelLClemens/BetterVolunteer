"""The printed card pages (P1): the member's print page and reissue, and the short link a camera opens (/p/<code>), all behind the `card_print_enabled` switch."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.checkin import rotating
from apps.core import paper

from . import printcard, services

LAYOUTS = ("card", "sheet")
STATUS_CODES = {"valid": 200, "replaced": 410, "invalid": 400}


def _on():
    if not paper.settings().card_print_enabled:
        raise Http404


@require_safe
@login_required
@never_cache
def page(request):
    """The member's printable card: credit-card size, or a sheet of four with cut marks for A4 or Letter. Large type; the QR holds the long-lived token."""
    _on()
    mine = services.card_for(request.user)
    current = services.standing(request.user)
    layout = request.GET.get("layout")
    link = request.build_absolute_uri(
        reverse("card_print_check", args=[printcard.make_token(mine)])
    )
    context = {
        "layout": layout if layout in LAYOUTS else "card",
        "standing": current,
        "number": services.display_number(mine),
        "version": mine.version,
        "qr": rotating.svg(link),
        "copies": range(4),
    }
    return render(request, "levels/print.html", context)


@require_POST
@login_required
def reissue(request):
    """A lost card: raise the version so the old paper stops working at once, then show the new one."""
    _on()
    printcard.reissue(services.card_for(request.user), request.user)
    messages.success(
        request, _("Your card was replaced. Print the new one; the old one no longer works.")
    )
    return redirect("levels:card_print")


@require_safe
@never_cache
def check(request, token=""):
    """What a scan shows: valid or replaced, and the level; a signed-in team member of the holder's organisation also sees the display name and Active. Never hours, never an email address."""
    _on()
    result = printcard.check(token, request.user)
    response = render(
        request, "levels/print_check.html", {"check": result}, status=STATUS_CODES[result.status]
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
