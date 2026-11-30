"""Levels pages: the public ladder, the member's own card (level and Active or not) and the business verify page (a short link without a language prefix)."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.checkin import rotating
from apps.core import paper

from . import services

STATUS_CODES = {
    "valid": 200,
    "expired": 410,
    "invalid": 400,
}  # a card that is not valid is rejected


@require_safe
def ladder(request):
    """All 20 levels. A visitor sees every one locked; a member sees theirs and the way to the next."""
    current = services.standing(request.user) if request.user.is_authenticated else None
    return render(
        request, "levels/ladder.html", {"standing": current, "steps": services.steps(current)}
    )


@require_safe
@login_required
@never_cache
def card(request):
    """The member's own card: number, level, Active or not and a link a business can open for the next few minutes."""
    mine = services.card_for(request.user)
    current, member = services.read(request.user)
    now = timezone.now()
    token = services.make_token(mine, now)
    link = request.build_absolute_uri(reverse("card_verify", args=[token]))
    context = {
        "standing": current,
        "membership": member,
        "number": services.display_number(mine),
        "token": token,
        "link": link,
        "qr": rotating.svg(link),  # the same QR renderer as the venue check-in code (C7)
        "expires_at": services.token_expires_at(now),
        "print_enabled": paper.settings().card_print_enabled,  # P1: the link to the printable card
    }
    return render(request, "levels/card.html", context)


def _token_in(text):
    """The token from pasted text: the bare code, or the whole link."""
    text = text.strip().split("?")[0].rstrip("/")
    return text.rsplit("/v/", 1)[-1] if "/v/" in text else text


@require_safe
@never_cache
def lookup(request):
    """The business verify page without a token: paste the code or the link, then check it."""
    code = _token_in(request.GET.get("code", ""))
    if "/" in code:  # not a card code, and not a path the verify address can take
        return render(
            request, "levels/verify.html", {"check": services.Check("invalid")}, status=400
        )
    if code:
        return redirect("card_verify", token=code)
    return render(request, "levels/verify.html", {"check": None})


@require_safe
@never_cache
def verify(request, token):
    """Valid or expired, and for a valid card only the level and Active or not: never a name, an email address or hours."""
    result = services.check(token)
    response = render(
        request,
        "levels/verify.html",
        {"check": result, "token": token},
        status=STATUS_CODES[result.status],
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
