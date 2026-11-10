"""Public pages: the landing page, the nonprofit page and the business page."""

from django.conf import settings
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.accounts.services import start_url
from apps.core import markets
from apps.orgs.registry import browse as register
from apps.waitlist import config as waitlist_config
from apps.waitlist.forms import PartnerForm, partner_initial
from apps.waitlist.views import HONEYPOT

from . import offer


def home(request):
    """Landing page with the crowd hero; signed-in people go to their start page."""
    if request.user.is_authenticated:
        return redirect(start_url(request.user))
    return render(request, "pages/home.html", {"registers": _registers(request)})


def _registers(request):
    """The real count of organizations in the loaded registers, the visitor's market first (None while nothing is loaded)."""
    return register.summary(first=markets.of(request))


@require_safe
def nonprofits(request):
    """For nonprofits: what they get, and the count of organizations already listed from the official registers."""
    return render(request, "pages/nonprofits.html", {"registers": _registers(request)})


@require_safe
@never_cache
def businesses(request):
    """For businesses: the one 5% offer, real counts above the founder's floors, and the founding-partner form for a visitor while sign-up is by invitation (anyone else sees Register). It carries a form token, so a shared cache must never keep it."""
    partner = settings.INVITE_ONLY and not request.user.is_authenticated
    context = {
        **offer.terms(),
        "counts": offer.counts(),
        "form": PartnerForm(initial=partner_initial()) if partner else None,
        "honeypot": HONEYPOT,
        "purge_days": waitlist_config.settings().purge_unconfirmed_days,
    }
    return render(request, "pages/businesses.html", context)
