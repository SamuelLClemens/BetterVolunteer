"""Public pages: the landing page, the nonprofit page, the business page, other opportunities and the pages that wait for sign-off (About, Terms, Accessibility, Contact, privacy)."""

import logging

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.accounts.services import start_url
from apps.core import markets
from apps.measures.impact import page as impact_page
from apps.orgs import door
from apps.orgs.registry import browse as register
from apps.waitlist import config as waitlist_config
from apps.waitlist import throttle
from apps.waitlist.forms import PartnerForm, partner_initial
from apps.waitlist.views import HONEYPOT, TOO_MANY

from . import drafts, elsewhere, explainer, offer, public
from .forms import ContactForm
from .models import ContactMessage

logger = logging.getLogger(__name__)


def home(request):
    """Landing page with the crowd hero; signed-in people go to their start page."""
    if request.user.is_authenticated:
        return redirect(start_url(request.user))
    return render(
        request, "pages/home.html", {"registers": _registers(request), "proof": _proof(request)}
    )


def _proof(request):
    """The Impact page's totals for the visitor's country, only those at or over the privacy floor and at most three (BV-UI-R2); `starting` is true while none passes."""
    try:
        found = impact_page(markets.of(request))
    except Exception as error:  # noqa: BLE001  (the strip is a nicety: the landing page never fails because the counts did)
        logger.warning("home proof strip left out: %s", type(error).__name__)
        return None
    shown = [tile for tile in found["tiles"] if tile.cell.state == "value"][:3]
    return {"country_name": found["country_name"], "tiles": shown, "starting": not shown}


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
    own = (
        markets.of(request) if markets.single() else ""
    )  # BV-SEP1: the form offers this site's country only
    context = {
        **offer.terms(),
        "counts": offer.counts(),
        "form": PartnerForm(initial=partner_initial(own), market=own) if partner else None,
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


def _must_be_open(name):
    if not public.is_open(name):
        raise Http404(f"The {name} page is not open yet")


@require_safe
def about(request):
    """About (L6b): the mission, the named people and the entity, from data/about.json. A 404 until its switch is on and the data is complete."""
    _must_be_open("about")
    return render(
        request,
        "pages/about.html",
        {**public.about(get_language() or "en"), "explainer": explainer.enabled()},
    )


def _legal_page(name, template):
    @require_safe
    def view(request):
        _must_be_open(name)
        return render(request, template, {"legal": public.legal(name, get_language() or "en")})

    view.__doc__ = f"The approved text of the {name} page (L6b), with its version and date; a 404 until its switch is on and the text is complete."
    return view


terms = _legal_page("terms", "pages/terms.html")
accessibility = _legal_page("accessibility", "pages/accessibility.html")


@require_safe
def privacy(request):
    """Privacy: the location part that is live, then (L6b) the approved full notice once its switch is on."""
    extra = public.legal("privacy", get_language() or "en") if public.is_open("privacy") else None
    return render(request, "pages/privacy.html", {"notice": extra})


def _draft(name):
    @require_safe
    @never_cache
    def view(request):
        draft = drafts.page(name)
        if draft is None or (get_language() or "en") != "en":
            raise Http404("No draft here")
        response = render(request, "pages/draft.html", {"draft": draft})
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response

    view.__doc__ = f"Hidden DRAFT of the {name} page (BV-L1): a 404 while `enabled` in data/drafts.json is false, and in any language but English."
    return view


draft_about = _draft("about")
draft_terms = _draft("terms")
draft_privacy = _draft("privacy")


@require_http_methods(["GET", "POST"])
@never_cache
def contact(request):
    """Contact (L6b): the address and a form whose messages are kept for staff in the admin. A 404 until its switch is on and an address is set. Same limits and honeypot as the waiting list."""
    _must_be_open("contact")
    info, status = public.contact(), 200
    form = ContactForm(request.POST or None) if info["form"] else None
    if form is not None and request.method == "POST":
        if request.POST.get(HONEYPOT):
            throttle.trapped(request)
            return redirect(
                "pages:contact_thanks"
            )  # a script gets the usual answer and nothing is kept
        if not throttle.client_ok(request, "contact"):
            form.add_error(None, TOO_MANY)
            status = 429
        elif form.is_valid():
            if not throttle.address_ok("contact", form.cleaned_data["email"]):
                form.add_error(None, TOO_MANY)
                status = 429
            else:
                data = form.cleaned_data
                ContactMessage.objects.create(
                    name=data["name"],
                    email=data["email"],
                    message=data["message"],
                    language=get_language() or "",
                )
                return redirect("pages:contact_thanks")
    context = {"address": info["address"], "form": form, "honeypot": HONEYPOT}
    return render(request, "pages/contact.html", context, status=status)


@require_safe
@never_cache
def contact_thanks(request):
    """The same words after every send, including a script's."""
    _must_be_open("contact")
    response = render(request, "pages/contact_thanks.html")
    response["X-Robots-Tag"] = "noindex"
    return response
