"""Public pages: the landing page, the nonprofit page and the business page."""

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.accounts.services import start_url
from apps.core import markets
from apps.orgs import door
from apps.orgs.registry import browse as register
from apps.waitlist import config as waitlist_config
from apps.waitlist.forms import PartnerForm, partner_initial
from apps.waitlist.views import HONEYPOT

from . import elsewhere, offer


def home(request):
    """Landing page with the crowd hero; signed-in people go to their start page."""
    if request.user.is_authenticated:
        return redirect(start_url(request.user))
    return render(request, "pages/home.html", {"registers": _registers(request)})


def _registers(request):
    """The real count of organizations in the loaded registers, the visitor's market first (None while nothing is loaded)."""
    return register.summary(markets.of(request))


@require_safe
def nonprofits(request):
    """For nonprofits (L8a): the search for your own nonprofit first, the real count of organizations already listed from the official registers, then how claiming and posting a day work."""
    places = door.places(request)
    context = {
        "registers": _registers(request),
        "places": places,
        "selected": places[0].code if places else "",
        "number": places[0].number if places else "",
    }
    return render(request, "pages/nonprofits.html", context)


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


@require_safe
def other_opportunities(request):
    """Other opportunities (R1a): the volunteering platforms of the visitor's market with a link to each, then the few dated national days; Better Volunteer does not run or check them. A 404 while both switches of `data/external-links.json` and `data/national-days.json` are off (legal items 59 and 60)."""
    if not elsewhere.is_open():
        raise Http404("Other opportunities are not open yet")
    market = markets.of(request)
    code = get_language() or "en"
    context = {
        "platforms": elsewhere.platforms(market, code),
        "days": elsewhere.coming_up(market, code),
        "market_name": markets.name(market),
    }
    return render(request, "pages/other_opportunities.html", context)
