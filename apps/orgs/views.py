"""Organization pages: register, the public page, the dashboard and the page editor (team pages are in team.py)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.bizpage import public as bizpage
from apps.core import markets
from apps.events import services as days
from apps.external import services as external
from apps.jobs import services as jobs

from . import dashboard as overview
from . import documents, door, profile, services
from .access import manage
from .enrich import show
from .forms import ProfileForm, RegisterForm
from .imported import claim_key
from .models import COUNTRIES, KINDS, Organization
from .registry import listing
from .registry import services as registry

KIND_CODES = [code for code, _label in KINDS]
COUNTRY_CODES = [code for code, _label in COUNTRIES]
NAME_MAX, CITY_MAX = (
    120,
    80,
)  # the Organization field sizes: an official name that is longer cannot replace the typed one


@require_http_methods(["GET", "POST"])
def new(request):
    """Register a nonprofit or a business (`?kind=`, `?country=`); people without an account join first and come straight back.

    A nonprofit that gives a register number sees what the register says and confirms before it is registered.
    The number never approves anything: an administrator still reviews every organization.
    """
    kind = request.GET.get("kind") or request.POST.get("kind")
    kind = kind if kind in KIND_CODES else ""
    if not request.user.is_authenticated:
        params = {"next": request.get_full_path(), **({"as": kind} if kind else {})}
        return redirect(f"{reverse('accounts:join')}?{urlencode(params)}")
    country = request.GET.get("country")
    # The form opens on the visitor's country version unless the address names a country (slice L5a).
    opens_on = markets.of(request) if country is None else country
    initial = {
        "kind": kind or "nonprofit",
        **({"country": opens_on} if opens_on in COUNTRY_CODES else {}),
        **(listing.prefill(country, request.GET.get("number")) if kind != "business" else {}),
    }
    form = RegisterForm(request.POST or None, initial=initial, market=markets.of(request))
    result = None
    if request.method == "POST" and "change" not in request.POST and form.is_valid():
        data = form.cleaned_data
        result = registry.check(data["country"], data["kind"], data["identifier"])
        if not result.asks or request.POST.get("confirm") == result.identifier:
            return _register(request, form, result)
    context = {"form": form, "kind": form["kind"].value()}
    return render(
        request, "orgs/new.html", context | {"check": result if result and result.asks else None}
    )


def _register(request, form, result):
    data = {key: value for key, value in form.cleaned_data.items() if key != "identifier"}
    official = result.match
    if official and request.POST.get("use_official") and len(official.name) <= NAME_MAX:
        data["name"], data["city"] = official.name, official.city[:CITY_MAX]
    try:
        org = services.register(request.user, data, check=result)
    except services.RuleError as error:
        form.add_error(None, str(error))
        return render(request, "orgs/new.html", {"form": form, "kind": data["kind"], "check": None})
    messages.success(
        request,
        _("Your organization is registered. Only your team can see its page until we approve it."),
    )
    if documents.asked(org):  # in no register (a church, a school, a library): proof comes next
        return redirect("orgs:proof", org=org.slug)
    return redirect("orgs:dashboard", org=org.slug)


@require_safe
def page(request, org):
    """The organization's public page: visible once approved; until then only its own team sees it."""
    org = get_object_or_404(Organization, slug=org)
    request.track = org.kind  # the page wears its organisation's colours (TR1), whoever looks
    role = services.role_of(request.user, org)
    if not org.is_approved and role is None:
        raise Http404
    context = {
        "org": org,
        "role": role,
        "days": days.public_for_org(org) if org.is_approved else [],
        "jobs": jobs.public_for_org(org),  # [] while J1 is off
        "registry_badge": registry.badge(org),
        "extras": profile.public(org)
        or bizpage.extras(org, role, request.user),  # NP1 or BZ1 and BZ3
    }
    key = claim_key(org) if org.is_approved else None
    if key:
        context["rich"] = show.view(
            show.row_for(*key, open_fetch=True, name=org.name), org=org, extras=context["extras"]
        )
    return render(request, "orgs/page.html", context)


@require_safe
@manage
def dashboard(request, org, mine):
    """The team's start page: a nonprofit sees its hours, days and calendar, a business its plan and facts (docs/MOCKUPS.md)."""
    context = {
        "org": org,
        "mine": mine,
        "dash": overview.build(org),
        "people": org.memberships.count(),
        "can_edit": services.may_edit(mine.role),
        "can_invite": services.may_manage_team(mine.role),
        "can_post": org.is_approved and days.runs_days(org) and days.may_run_days(mine.role),
        "registry_badge": registry.badge(org),
        "waiting": door.waiting(org),
        "calendar_feed_url": external.dashboard_url(org, mine.role),  # "" while R1b is off
    }
    context["proof_asked"] = services.may_edit(mine.role) and documents.asked(org)
    context["proof_added"] = context["proof_asked"] and org.documents.exists()
    return render(request, "orgs/dashboard.html", context)


@require_http_methods(["GET", "POST"])
@manage
def edit(request, org, mine):
    """Edit the public page; other roles see the details but cannot change them."""
    can_edit = services.may_edit(mine.role)
    form = ProfileForm(request.POST or None, instance=org) if can_edit else None
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if form.is_valid():
            form.save()
            messages.success(request, _("Your page was saved."))
            return redirect("orgs:edit", org=org.slug)
    context = {
        "org": org,
        "form": form,
        "can_edit": can_edit,
        "has_imported": claim_key(org) is not None,
        "banner_on": profile.enabled() and org.kind == "nonprofit",
    }
    return render(request, "orgs/edit.html", context)
