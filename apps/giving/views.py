"""The business team's pages of giving pledges (BZ4): the list, Make a pledge, Change, Send to staff and Withdraw. Owners and admins act; the rest of the team reads. Every page answers 404 for a nonprofit and while `pledges_enabled` in data/giving.json is false."""

from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.access import manage

from . import config, discount, draw, gift, services
from .forms import PledgeForm, initial_of
from .models import GivingPledge


def switched(view):
    """404 while the switch is off or for a nonprofit: the feature does not exist then."""

    @wraps(view)
    def wrapper(request, org, *args, **kwargs):
        if not config.enabled():
            raise Http404
        return view(request, org, *args, **kwargs)

    return wrapper


def _business(org):
    if org.kind != "business":
        raise Http404


def _back(org):
    return redirect("giving:manage", org=org.slug)


@require_safe
@switched
@manage
def overview(request, org, mine):
    _business(org)
    pledges = list(org.giving_pledges.all())
    for pledge in pledges:
        live = pledge.state == "approved" and discount.shown(pledge)
        pledge.team_view = discount.team_view(pledge) if live else None
        pledge.gift_view = gift.team_view(pledge)
        pledge.draw_view = draw.team_view(pledge) if pledge.draw else None
        pledge.received = (
            pledge.kind == "donation"
            and config.donation_pledges_enabled()
            and services.received(pledge)
        )
    context = {
        "org": org,
        "pledges": pledges,
        "can_edit": services.may_give(request.user, org),
    }
    return render(request, "giving/manage.html", context)


@require_http_methods(["GET", "POST"])
@switched
@manage
def edit(request, org, mine, pk=None):
    """Make a pledge (no `pk`) or change one; a change to an approved pledge sends it back to staff."""
    _business(org)
    pledge = get_object_or_404(GivingPledge, pk=pk, organization=org) if pk else None
    if not services.may_give(request.user, org):
        messages.error(request, _("Owners and admins of an approved business make pledges."))
        return _back(org)
    form = PledgeForm(
        request.POST or None, business=org, initial=initial_of(pledge) if pledge else None
    )
    if request.method == "POST" and form.is_valid():
        try:
            if pledge:
                services.change(request.user, pledge, **form.pledge_fields())
            else:
                pledge = services.create(request.user, org, **form.pledge_fields())
        except ValidationError as error:
            form.add_service_errors(error)
        else:
            messages.success(request, _("Saved: %(title)s.") % {"title": pledge.title})
            return _back(org)
    return render(request, "giving/form.html", {"org": org, "form": form, "pledge": pledge})


def _act(request, org, pk, action, done):
    _business(org)
    pledge = get_object_or_404(GivingPledge, pk=pk, organization=org)
    try:
        action(request.user, pledge)
    except PermissionDenied:
        messages.error(request, _("Owners and admins of an approved business do this."))
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(request, done % {"title": pledge.title})
    return _back(org)


@require_POST
@switched
@manage
def submit(request, org, mine, pk):
    return _act(
        request,
        org,
        pk,
        services.submit,
        _("Sent to staff: %(title)s. It shows on your page once they approve it."),
    )


@require_POST
@switched
@manage
def withdraw(request, org, mine, pk):
    return _act(request, org, pk, services.withdraw, _("Withdrawn: %(title)s."))
