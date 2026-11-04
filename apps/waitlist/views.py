"""Waiting-list pages: join (the same answer for a new and an existing address), the confirmation button, and remove. Every address a person types gets the same page back, so nothing says who is on the list."""

from django.conf import settings
from django.shortcuts import redirect, render
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.accounts.models import DOORS

from . import config, services, throttle
from .forms import JoinForm, RemoveForm

HONEYPOT = "wl_extra"  # a field people never see; a script that fills every field fills it
DOOR_CODES = {code for code, _label in DOORS}
TOO_MANY = _("Too many tries from here. Please wait a few minutes and try again.")


def _noindex(response):
    response["X-Robots-Tag"] = "noindex"
    return response


def _initial(request):
    """What the form starts with: the door from `?as=` (a join page sends it), the page's language, Israel for Hebrew."""
    door = request.POST.get("door") or request.GET.get("as")
    language = get_language() or "en"
    return {
        "door": door if door in DOOR_CODES else "member",
        "language": language if language in dict(settings.LANGUAGES) else "en",
        "country": "IL" if language == "he" else "",
        "email": request.POST.get("email", ""),
    }


@require_http_methods(["GET", "POST"])
@never_cache
def join(request):
    """The form. A POST from the Join page with `prefill` only carries the typed address over (never in a URL) and shows the form."""
    if request.method == "POST" and "prefill" not in request.POST:
        if request.POST.get(HONEYPOT):
            throttle.trapped(request)
            return redirect("waitlist:thanks")  # a script gets the usual answer and nothing is kept
        form = JoinForm(request.POST)
        status = 200
        if not throttle.client_ok(request, "join"):
            form.add_error(None, TOO_MANY)
            status = 429
        elif form.is_valid():
            if not throttle.address_ok("join", form.cleaned_data["email"]):
                form.add_error(None, TOO_MANY)
                status = 429
            else:
                services.join(form.cleaned_data)
                return redirect("waitlist:thanks")
    else:
        form, status = JoinForm(initial=_initial(request)), 200
    context = {
        "form": form,
        "honeypot": HONEYPOT,
        "counts": services.public_counts(),
        "purge_days": config.settings().purge_unconfirmed_days,
    }
    return render(request, "waitlist/join.html", context, status=status)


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
