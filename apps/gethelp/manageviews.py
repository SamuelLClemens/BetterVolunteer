"""The nonprofit team's pages for its services (slice NP3; legal items 91 (a) and 182 to 185, OFF): the list, one form to list or change a service and the button that removes one. The whole team reads the list; owners and admins change it. The pages answer 404 while the switch is off and for a business."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.access import manage

from . import config, listing, services
from .forms import ServiceForm
from .models import HelpService


def _open(org):
    if not config.settings().services_enabled or org.kind != "nonprofit":
        raise Http404


def _may(mine):
    if not services.may_change(mine.role):
        raise PermissionDenied


@require_safe
@manage
def index(request, org, mine):
    _open(org)
    return render(
        request,
        "gethelp/manage.html",
        {
            "org": org,
            "listings": listing.build_many(services.for_team(org), org=org),
            "can_change": services.may_change(mine.role),
            "limit": config.settings().max_services,
            "search_on": config.settings().search_on,
        },
    )


def _form(request, org, mine, row):
    """One form for a new service (`row` None) or a changed one: field errors beside their fields, a broken rule as a sentence."""
    form = ServiceForm(
        request.POST or None, org=org, initial=ServiceForm.initial_of(row) if row else None
    )
    if request.method == "POST" and form.is_valid():
        try:
            if row is None:
                services.add(org, mine.role, form.cleaned_data)
            else:
                services.change(org, mine.role, row.pk, form.cleaned_data)
        except services.Invalid as bad:
            for field, message in bad.errors.items():
                form.add_error(field if field in form.fields else None, message)
        except services.RuleError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, _("Your service is saved."))
            return redirect("gethelp:manage", org=org.slug)
    return render(request, "gethelp/form.html", {"org": org, "form": form, "row": row})


@require_http_methods(["GET", "POST"])
@manage
def new(request, org, mine):
    _open(org)
    _may(mine)
    return _form(request, org, mine, None)


@require_http_methods(["GET", "POST"])
@manage
def edit(request, org, mine, pk):
    _open(org)
    _may(mine)
    return _form(request, org, mine, get_object_or_404(HelpService, pk=pk, org=org))


@require_POST
@manage
def remove(request, org, mine, pk):
    _open(org)
    _may(mine)
    try:
        services.remove(org, mine.role, pk)
    except services.RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("The service was removed."))
    return redirect("gethelp:manage", org=org.slug)
