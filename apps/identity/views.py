"""Identity pages (slice ID1): the member's page, the start of a hosted check (a POST, then a redirect), the provider's signed webhook and a nonprofit team's page for a check made in person. Every part answers 404 while its switch is off."""

import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.csp import csp_override
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError
from apps.quests import minors

from . import config, rules, signing
from .models import IdentityCheck

MAX_BODY = 200_000
LABELS = {
    "identity_card": gettext_lazy("Identity card"),
    "passport": gettext_lazy("Passport"),
    "driving_licence": gettext_lazy("Driving licence"),
    "other": gettext_lazy("Other official document"),
}


def start_csp():
    """The site's policy, widened for the one page that holds the start form: its POST is redirected to the provider's hosted page, and a browser applies `form-action` to that redirect."""
    csp = dict(settings.SECURE_CSP)
    csp["form-action"] = [*csp["form-action"], config.host()]
    return csp


@login_required
@never_cache
@require_safe
@csp_override(start_csp())
def index(request):
    mine = IdentityCheck.objects.filter(user=request.user)
    if not (config.provider_on() or config.in_person_on() or mine.exists()):
        raise Http404
    shown = rules.latest(request.user)
    context = {
        "latest": shown,
        "verified": rules.is_verified(request.user),
        "can_start": config.provider_on()
        and not minors.is_minor(request.user)
        and not rules.is_verified(request.user),
        "returned": request.GET.get("done") == "1",
    }
    return render(request, "identity/index.html", context)


@login_required
@never_cache
@require_POST
def start(request):
    if not config.provider_on():
        raise Http404
    callback = request.build_absolute_uri(reverse("identity:index")) + "?done=1"
    try:
        url = rules.start(request.user, callback, request.POST.get("moment", ""))
    except RuleError as problem:
        messages.error(request, str(problem))
        return redirect("identity:index")
    return redirect(url, permanent=False)


@csrf_exempt
@require_POST
def webhook(request):
    """The provider's call: refused unless the signature matches; answers 200 for anything accepted or already done so the provider stops retrying."""
    if not config.provider_on():
        raise Http404
    body = request.body[:MAX_BODY]
    if not signing.verify(
        config.secret("WEBHOOK_SECRET"), request.headers, body, config.tolerance()
    ):
        return HttpResponseForbidden()
    try:
        payload = json.loads(body)
    except ValueError:
        return HttpResponse(status=400)
    if isinstance(payload, dict):
        rules.finish(payload)
    return HttpResponse(status=200)


@manage
def team(request, org, mine):
    """A coordinator, admin or owner records a check made in person: the kind of document, the outcome and who saw it; nothing is copied."""
    if not config.in_person_on() or org.kind != "nonprofit":
        raise Http404
    can_record = mine.role in rules.CHECKERS
    people = (
        get_user_model()
        .objects.filter(signups__event__org=org)
        .distinct()
        .order_by("display_name", "pk")
    )
    if request.method == "POST":
        person = get_object_or_404(people, pk=_int(request.POST.get("person")))
        try:
            rules.record_in_person(
                org,
                request.user,
                person,
                request.POST.get("document_type", ""),
                request.POST.get("outcome") == "verified",
                request.POST.get("over_18") == "1",
            )
        except RuleError as problem:
            messages.error(request, str(problem))
        else:
            messages.success(request, _("The check was recorded."))
            return redirect("identity:team", org=org.slug)
    done = IdentityCheck.objects.filter(org=org, method="in_person").select_related(
        "user", "checked_by"
    )[:30]
    context = {
        "org": org,
        "can_record": can_record,
        "people": [(p.pk, p.display_name or _("Volunteer")) for p in people],
        "documents": [(kind, LABELS.get(kind, kind)) for kind in config.document_types()],
        "done": done,
    }
    return render(request, "identity/team.html", context)


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
