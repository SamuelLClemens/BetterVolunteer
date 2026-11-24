"""The business's pages of the benefit engine (G4): List an offer (made and sent to staff in one step) and Withdraw. Owners and admins act; the rules are `inventory.may_list`, `create`, `submit` and `withdraw`. Every page answers 404 while `enabled` in data/benefits.json is false."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.orgs.access import manage

from . import inventory
from .access import switched
from .forms import OfferForm
from .models import Offer


def _business(org):
    if org.kind != "business":
        raise Http404  # nonprofits give no offers


def _back(org):
    return redirect("rewards:offers", org=org.slug)


@switched
@require_http_methods(["GET", "POST"])
@manage
def new(request, org, mine):
    """List an offer: it is made and sent to staff in one step, because a draft nobody can change would only wait."""
    _business(org)
    if not inventory.may_list(request.user, org):
        messages.error(
            request,
            _(
                "Owners and admins of an approved business list offers. Ask one of them, or wait until your business is approved."
            ),
        )
        return _back(org)
    form = OfferForm(request.POST or None, business=org)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                offer = inventory.create(request.user, org, **form.offer_fields())
                inventory.submit(request.user, offer)
        except ValidationError as error:
            form.add_service_errors(error)
        else:
            messages.success(
                request,
                _("Sent to staff: %(title)s. It shows to members once staff approve it.")
                % {"title": offer.title},
            )
            return _back(org)
    return render(request, "benefits/new.html", {"org": org, "form": form})


@switched
@require_POST
@manage
def withdraw(request, org, mine, pk):
    """Take an offer back: nothing more is released, and units already held or claimed stay valid."""
    _business(org)
    offer = get_object_or_404(Offer, pk=pk, business=org)
    try:
        inventory.withdraw(request.user, offer)
    except PermissionDenied:
        messages.error(request, _("Owners and admins take an offer back."))
    else:
        messages.success(
            request,
            _(
                "Withdrawn: %(title)s. Nothing more is released; units already held or claimed stay valid."
            )
            % {"title": offer.title},
        )
    return _back(org)
