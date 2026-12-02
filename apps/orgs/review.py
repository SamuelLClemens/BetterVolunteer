"""The staff review screen (L8a): a registration beside what the official register says about the number it gave, then Approve or Not approved.

Staff only (a signed-in member who is not staff gets a 403). It decides nothing by itself: the register match is evidence, the decision is the reviewer's, and the rules are the same `services.settled` that the admin uses. English only, like the admin it sits beside (the whole page is rendered in English and left to right, whichever language the address names); every page says noindex.
"""

from dataclasses import dataclass
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone, translation
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from . import services
from .models import COUNTRIES, Organization
from .registry import services as registry

NOTE_MAX = 300  # the length of Organization.status_note, which the team reads
DECISIONS = {"approved": "approved", "rejected": "rejected"}


@dataclass(frozen=True)
class Row:
    """One thing the registrant typed beside what the register says: `verdict` is "same", "differs" or "open" (nothing to compare)."""

    label: str
    given: str
    register: str
    verdict: str


def staff_only(view):
    """Signed in and staff with the right to change organizations; the page is never cached and never indexed."""

    @wraps(view)
    @never_cache
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("accounts:login"))
        if not (request.user.is_staff and request.user.has_perm("orgs.change_organization")):
            raise PermissionDenied
        with translation.override(
            "en"
        ):  # English and left to right whatever the address says, like the admin
            response = view(request, *args, **kwargs)
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response

    return wrapper


def _city_verdict(given, official):
    mine, theirs = given.casefold().strip(), official.casefold().strip()
    if not mine or not theirs:
        return "open"
    return "same" if mine in theirs or theirs in mine else "differs"


def rows(org):
    """The comparison, one row per fact: name, city, country, the number and the register's standing (empty when no number was given)."""
    claim = getattr(org, "registry_claim", None)
    if claim is None:
        return []
    candidate = registry.adapter_for(
        claim.country
    )  # the country's words, whether or not its register is loaded today
    number = str(candidate.identifier_name) if candidate else "register number"
    number = number[:1].upper() + number[1:]  # "EIN", "Amuta number"
    found = claim.state != "unmatched"
    official = " / ".join(part for part in (claim.official_name, claim.official_name_alt) if part)
    names = dict(COUNTRIES)
    standing = {"matched": "Active", "inactive": "Not active", "unmatched": "Not found"}
    return [
        Row(
            "Name",
            org.name,
            official or "-",
            "open" if not found else ("differs" if registry.names_differ(org.name, claim) else "same"),
        ),
        Row("City", org.city or "-", claim.official_city or "-", _city_verdict(org.city, claim.official_city)),
        Row(
            "Country",
            str(names.get(org.country, org.country)),
            str(names.get(claim.country, claim.country)),
            "same" if org.country == claim.country else "differs",
        ),
        Row(number, claim.identifier, claim.identifier if found else "Not found", "same" if found else "differs"),
        Row("Register status", "-", standing[claim.state], "same" if claim.state == "matched" else "differs"),
    ]  # fmt: skip


def decide(pk, decision, reviewer, note):
    """Record the decision on an organization that still waits and return it, or None when someone else already decided. The row is locked while it is read and changed, so two reviewers cannot both decide."""
    with transaction.atomic():
        org = Organization.objects.select_for_update(of=("self",)).get(pk=pk)
        if org.status != "pending":
            return None
        org.status, org.status_note = DECISIONS[decision], note
        org.reviewed_by, org.reviewed_at = reviewer, timezone.now()
        org.save(update_fields=["status", "status_note", "reviewed_by", "reviewed_at"])
    services.settled(
        org
    )  # deletes the proof, announces an approval: after the commit, as the admin does
    return org


@require_safe
@staff_only
def queue(request):
    """Registrations that wait, the oldest first, each with what the register said and a way in."""
    waiting = (
        Organization.objects.filter(status="pending")
        .select_related("registry_claim")
        .order_by("created_at", "id")
    )
    items = [
        {"org": org, "flags": [str(flag) for flag in registry.flags(org)]} for org in waiting[:200]
    ]
    return render(
        request, "orgs/review_queue.html", {"items": items, "more": waiting.count() > 200}
    )


@require_http_methods(["GET", "POST"])
@staff_only
def review(request, pk):
    """One registration beside the register's evidence; POST records Approve or Not approved with a note the team reads."""
    org = get_object_or_404(Organization.objects.select_related("registry_claim"), pk=pk)
    if request.method == "POST":
        decision, note = (
            request.POST.get("decision"),
            request.POST.get("note", "").strip()[:NOTE_MAX],
        )
        if decision not in DECISIONS:
            messages.error(request, "Choose Approve or Not approved.")
        elif decision == "rejected" and not note:
            messages.error(request, "Say why in the note, so the team knows what to fix.")
        elif decide(org.pk, decision, request.user, note) is None:
            messages.error(request, "Someone else already decided this registration.")
        else:
            messages.success(request, "Approved." if decision == "approved" else "Not approved.")
        return redirect("orgs:review", pk=org.pk)
    claim = getattr(org, "registry_claim", None)
    rival = (
        [
            claimed.org
            for claimed in registry.claims(claim.country, claim.identifier, exclude=org).select_related("org")
        ]
        if claim
        else []
    )  # fmt: skip
    context = {
        "org": org,
        "claim": claim,
        "rows": rows(org),
        "flags": [str(flag) for flag in registry.flags(org, conflict=bool(rival))],
        "rival": rival,
        "owners": org.memberships.filter(role="owner").select_related("user"),
        "people": org.memberships.count(),
        "documents": org.documents.all(),
        "source": getattr(registry.adapter_for(claim.country), "source_names", "") if claim else "",
    }
    return render(request, "orgs/review.html", context)
