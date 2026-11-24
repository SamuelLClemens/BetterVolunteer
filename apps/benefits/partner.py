"""The referral partner's pages (G6): nominate a member for first access to the Community Pool by email address, see who accepted and how many requests are waiting, and end a nomination. For owners and admins of a nonprofit that staff made a referral partner; any other organisation gets a 404, and so does every page while `pool_enabled` in data/benefits.json is false. Nothing here stores or asks for a reason."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.orgs.access import manage

from . import referral
from .access import pooled
from .models import Nomination


def _partner(org):
    if referral.partner_of(org) is None:
        raise Http404  # only a referral partner has these pages


@pooled
@require_http_methods(["GET", "POST"])
@manage
def referrals(request, org, mine):
    """Nominate a member and read the list. The answer to a nomination is always the same sentence, so nobody learns from it whether an address belongs to a member."""
    _partner(org)
    if not referral.may_nominate(request.user, org):
        messages.error(request, _("Owners and admins nominate members. Ask one of them."))
        return redirect("orgs:dashboard", org=org.slug)
    if request.method == "POST":
        try:
            referral.offer(request.user, org, request.POST.get("email", ""))
        except referral.Refused as error:
            messages.error(request, str(error))
        else:
            messages.success(
                request,
                _(
                    "Request sent. If a member uses that address, they will see it on their Rewards page and choose whether to accept."
                ),
            )
        return redirect("benefits:referrals", org=org.slug)
    return render(
        request, "benefits/referrals.html", {"org": org, "view": referral.partner_view(org)}
    )


@pooled
@require_POST
@manage
def referral_end(request, org, mine, pk):
    """End one nomination (waiting or accepted): the member stops having first access through this nonprofit."""
    _partner(org)
    row = get_object_or_404(Nomination, pk=pk, partner=org)
    try:
        referral.end(request.user, org, row)
    except PermissionDenied:
        messages.error(request, _("Owners and admins end a nomination."))
    else:
        messages.success(request, _("Ended. This member no longer has first access through you."))
    return redirect("benefits:referrals", org=org.slug)
