"""Organization pages: register, the public page, the dashboard and the page editor (team pages are in team.py)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.events import services as days
from apps.hours import services as hours

from . import services
from .access import manage
from .forms import OrganizationForm, RegisterForm
from .models import KINDS, Organization

KIND_CODES = [code for code, _label in KINDS]


@require_http_methods(["GET", "POST"])
def new(request):
    """Register a nonprofit or a business (`?kind=`); people without an account join first and come straight back."""
    kind = request.GET.get("kind") or request.POST.get("kind")
    kind = kind if kind in KIND_CODES else ""
    if not request.user.is_authenticated:
        params = {"next": request.get_full_path(), **({"as": kind} if kind else {})}
        return redirect(f"{reverse('accounts:join')}?{urlencode(params)}")
    form = RegisterForm(request.POST or None, initial={"kind": kind or "nonprofit"})
    if request.method == "POST" and form.is_valid():
        try:
            org = services.register(request.user, form.cleaned_data)
        except services.RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(
                request,
                _(
                    "Your organization is registered. Only your team can see its page until we approve it."
                ),
            )
            return redirect("orgs:dashboard", org=org.slug)
    return render(request, "orgs/new.html", {"form": form, "kind": form["kind"].value()})


@require_safe
def page(request, org):
    """The organization's public page: visible once approved; until then only its own team sees it."""
    org = get_object_or_404(Organization, slug=org)
    role = services.role_of(request.user, org)
    if not org.is_approved and role is None:
        raise Http404
    context = {
        "org": org,
        "role": role,
        "days": days.public_for_org(org) if org.is_approved else [],
    }
    return render(request, "orgs/page.html", context)


@require_safe
@manage
def dashboard(request, org, mine):
    context = {
        "org": org,
        "mine": mine,
        "people": org.memberships.count(),
        "soon": days.for_org(org, soon=True) if org.kind == "nonprofit" else [],
        "hours": hours.totals_for_org(org) if org.kind == "nonprofit" else None,
    }
    return render(
        request, "orgs/dashboard.html", context | {"can_edit": services.may_edit(mine.role)}
    )


@require_http_methods(["GET", "POST"])
@manage
def edit(request, org, mine):
    """Edit the public page; other roles see the details but cannot change them."""
    can_edit = services.may_edit(mine.role)
    form = OrganizationForm(request.POST or None, instance=org) if can_edit else None
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if form.is_valid():
            form.save()
            messages.success(request, _("Your page was saved."))
            return redirect("orgs:edit", org=org.slug)
    return render(request, "orgs/edit.html", {"org": org, "form": form, "can_edit": can_edit})
