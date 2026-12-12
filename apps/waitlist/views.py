"""Waiting-list pages: join and the founding-partner form (the same answer for a new and an existing address), the confirmation button, and remove. Every address a person types gets the same page back, so nothing says who is on the list."""

from django.conf import settings
from django.shortcuts import redirect, render
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.accounts import services as accounts
from apps.accounts.models import DOORS
from apps.core import markets

from . import config, invites, services, throttle
from .forms import JoinForm, PartnerForm, RemoveForm, partner_initial
from .models import COUNTRIES

HONEYPOT = "wl_extra"  # a field people never see; a script that fills every field fills it
DOOR_CODES = {code for code, _label in DOORS}
TOO_MANY = _("Too many tries from here. Please wait a few minutes and try again.")


def _noindex(response):
    response["X-Robots-Tag"] = "noindex"
    return response


def _own(request):
    """The site's own country on a one-country site (BV-SEP1), else "": the country select offers it and "Another country" only."""
    return markets.of(request) if markets.single() else ""


def _initial(request):
    """What the form starts with: the door from `?as=` (a join page sends it), the country from `?country=`, the page's language, Israel for Hebrew."""
    door = request.POST.get("door") or request.GET.get("as")
    language = get_language() or "en"
    asked = request.GET.get("country")  # the Countries page sends "other" (CS4)
    own = _own(request)
    if own:  # BV-SEP1: a one-country site starts with its own country and offers no other
        asked = asked if asked in (own, "other") else own
    return {
        "door": door if door in DOOR_CODES else "member",
        "language": language if language in dict(settings.LANGUAGES) else "en",
        "country": asked if asked in dict(COUNTRIES) else "IL" if language == "he" else "",
        "email": request.POST.get("email", ""),
    }


def _send(request, form, extra=None):
    """Put a posted form through the limits and the list. Returns (the redirect to the thanks page, 200) when it was sent, else (None, the status to show the form with: 200, or 429 when a limit tripped)."""
    if not throttle.client_ok(request, "join"):
        form.add_error(None, TOO_MANY)
        return None, 429
    if form.is_valid():
        if not throttle.address_ok("join", form.cleaned_data["email"]):
            form.add_error(None, TOO_MANY)
            return None, 429
        services.join({**form.cleaned_data, **(extra or {})})
        return redirect("waitlist:thanks"), 200
    return None, 200


@require_http_methods(["GET", "POST"])
@never_cache
def join(request):
    """The form. A POST from the Join page with `prefill` only carries the typed address over (never in a URL) and shows the form."""
    if request.method == "POST" and "prefill" not in request.POST:
        if request.POST.get(HONEYPOT):
            throttle.trapped(request)
            return redirect("waitlist:thanks")  # a script gets the usual answer and nothing is kept
        form = JoinForm(request.POST, market=_own(request))
        done, status = _send(request, form)
        if done:
            return done
    else:
        form, status = JoinForm(initial=_initial(request), market=_own(request)), 200
    context = {
        "form": form,
        "honeypot": HONEYPOT,
        "counts": services.public_counts(),
        "purge_days": config.settings().purge_unconfirmed_days,
    }
    return render(request, "waitlist/join.html", context, status=status)


@require_http_methods(["GET", "POST"])
@never_cache
def partner(request):
    """The founding-partner form (slice L6a): the business page shows it and posts here, and a mistake comes back on this page. It is the waiting list with door business: the same limits, honeypot and one answer."""
    if request.method == "POST":
        if request.POST.get(HONEYPOT):
            throttle.trapped(request)
            return redirect("waitlist:thanks")
        form = PartnerForm(request.POST, market=_own(request))
        done, status = _send(request, form, {"door": "business"})
        if done:
            return done
    else:
        form, status = (
            PartnerForm(initial=partner_initial(_own(request)), market=_own(request)),
            200,
        )
    context = {
        "form": form,
        "honeypot": HONEYPOT,
        "purge_days": config.settings().purge_unconfirmed_days,
    }
    return _noindex(render(request, "waitlist/partner.html", context, status=status))


@require_safe
@never_cache
def thanks(request):
    """The same words after every send: a new address, one already listed, an account's address or a script."""
    return _noindex(render(request, "waitlist/thanks.html"))


@require_http_methods(["GET", "POST"])
@never_cache
def confirm(request, token):
    """A GET only shows a button (mail programs and scanners open links); the POST confirms, then the page shows the result."""
    entry = services.find(token)
    if entry is None:
        return _noindex(render(request, "waitlist/invalid.html", status=410))
    if request.method == "POST":
        services.confirm(token)
        return redirect("waitlist:confirm", token=token)
    return _noindex(render(request, "waitlist/confirm.html", {"entry": entry, "token": token}))


@require_http_methods(["GET", "POST"])
@never_cache
def remove(request):
    """Remove an address at once. Anyone may type an address; the answer is the same whether it was on the list or not."""
    form = RemoveForm(request.POST or None)
    status = 200
    if request.method == "POST":
        if not throttle.client_ok(request, "remove"):
            form.add_error(None, TOO_MANY)
            status = 429
        elif form.is_valid():
            if not throttle.address_ok("remove", form.cleaned_data["email"]):
                form.add_error(None, TOO_MANY)
                status = 429
            else:
                services.remove(form.cleaned_data["email"])
                return redirect("waitlist:removed")
    return _noindex(render(request, "waitlist/remove.html", {"form": form}, status=status))


@require_safe
@never_cache
def removed(request):
    return _noindex(render(request, "waitlist/removed.html"))


@require_safe
@never_cache
def invited(request, token):
    """The emailed invitation link (L9). Looking changes nothing (mail scanners open links): a working link remembers the address in this session and opens Join with it filled in; a used link goes to Log in; an unknown or expired one is one 410 page (the person stays on the waiting list)."""
    row = invites.find(token)
    if row is None or not row.is_open:
        return _noindex(render(request, "waitlist/invite_expired.html", status=410))
    if row.claimed_at:
        return redirect("accounts:login")
    accounts.remember_invited(request, row.email)
    return redirect("accounts:join")
