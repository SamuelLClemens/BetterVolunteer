"""Credentials pages (PS1): the member's own page (get a credential, choose who sees it, show the other country's), the public address of one credential, and the issuer's profile and public keys. Everything answers 404 while its switch in data/credentials.json is off."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.audience import services as audience
from apps.core import markets
from apps.profiles import editor
from apps.quests import minors

from . import claims, config, issue, keys, recognition, verify
from .models import Credential

MAX_PASTE = 20_000


def _gate(request):
    if not issue.may_hold(request.user):
        raise Http404


def _chip(row):
    return type("Chip", (), {"audience": row.audience, "lists": {n.pk for n in row.lists.all()}})()


@require_safe
@login_required
@never_cache
def index(request):
    _gate(request)
    user = request.user
    held = {
        (c.kind, c.code): c for c in Credential.objects.filter(owner=user).prefetch_related("lists")
    }
    rows = [{"offer": o, "credential": held.get((o.kind, o.code))} for o in issue.offers(user)]
    for row in rows:
        row["chip"] = _chip(row["credential"]) if row["credential"] else None
        row["status"] = verify.check(row["credential"]).status if row["credential"] else ""
    context = {
        "rows": rows,
        "choices": editor.choices(user),
        "my_lists": user.connection_lists.all(),
        "recognition_on": config.settings().recognition_enabled,
        "visiting": recognition.visiting(user),
        "recognised": user.recognised.filter(valid_until__gt=timezone.now()),
        "country": markets.name(issue.country_of(user)),
    }
    return render(request, "credentials/index.html", context)


@require_POST
@login_required
def get(request):
    _gate(request)
    try:
        issue.issue(request.user, request.POST.get("kind", ""), request.POST.get("code", ""))
    except keys.NoKey:
        messages.error(
            request, gettext("Credentials cannot be signed right now. Please try again later.")
        )
    except ValueError:
        messages.error(request, gettext("That credential is not available to you."))
    else:
        messages.success(
            request,
            gettext("Your credential is ready. Only you can see it until you choose who else can."),
        )
    return redirect("credentials:index")


@require_POST
@login_required
def share(request, token):
    _gate(request)
    row = get_object_or_404(Credential, token=token, owner=request.user)
    try:
        value, list_ids = audience.check(
            request.user, request.POST.get("audience", ""), request.POST.getlist("lists")
        )
    except ValueError:
        messages.error(request, gettext("That choice is not available."))
    else:
        row.audience = value
        row.save(update_fields=["audience"])
        row.lists.set(list_ids)
        messages.success(request, gettext("Saved."))
    return redirect("credentials:index")


@require_POST
@login_required
def present(request):
    _gate(request)
    try:
        recognition.recognise(request.user, request.POST.get("credential", "")[:MAX_PASTE])
    except recognition.Refused as refusal:
        messages.error(request, str(refusal))
    else:
        messages.success(request, gettext("That credential is recognised here."))
    return redirect("credentials:index")


def _may_open(request, row):
    """The audience rule, and for a person who is not signed in also the verify switch."""
    owner = row.owner
    item = audience.Item(
        owner.pk,
        row.audience,
        frozenset(n.pk for n in row.lists.all()),
        withdrawn=not owner.is_active,
        minor=minors.is_minor(owner),
    )
    signed_in = request.user.is_authenticated
    if not signed_in and not config.settings().verify_enabled:
        return False
    return audience.can_see(request.user, item)


@require_safe
@never_cache
def check(request, token):
    """The public address: valid, expired or withdrawn, and only the achievement, the issuing country and the dates. Never a name or an address of the member."""
    if not config.settings().issue_enabled:
        raise Http404
    row = verify.find(token)
    if row is None or row.issuer_country in markets.others() or not _may_open(request, row):
        raise Http404
    result = verify.check(row)
    if request.GET.get("format") == "jwt" and result.status == verify.VALID:
        response = HttpResponse(row.jwt, content_type="text/plain; charset=utf-8")
    else:
        response = render(
            request,
            "credentials/check.html",
            {"check": result, "credential": row, "country": markets.name(row.issuer_country)},
        )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_safe
def issuer(request, code):
    """This deploy's issuer profile and public signing keys (JSON), for a verifier or the other country's founder to copy the keys from."""
    if not config.settings().issue_enabled or code not in config.COUNTRIES:
        raise Http404
    if code in markets.others():
        raise Http404
    address = keys.issuer_id(code)
    return JsonResponse(
        {
            "@context": claims.CONTEXT,
            "id": address,
            "type": ["Profile"],
            "name": f"Better Volunteer ({code})",
            "url": address,
            "jwks": {"keys": keys.public_jwks(code)},
        }
    )
