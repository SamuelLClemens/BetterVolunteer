"""Pages of near-me search (slice N1): the search at /near-me/ and the team's causes page. The search is a plain GET form that works without JavaScript; it is a 404 while the switch is off, shows the visitor's market only (M1), and never receives, stores or logs a position: the browser's own position only reorders the cards inside the page."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import patch_cache_control
from django.views.decorators.http import require_http_methods, require_safe

from apps.core import markets
from apps.orgs import services as org_services
from apps.orgs.access import manage

from . import config, kinds, places, services
from . import search as lookup
from .forms import CausesForm, SearchForm
from .models import OrgCause

KM_PER_MILE = 1.609344
NEAREST, NEAREST_KM = 3, 1500  # the empty state's fallback: three nonprofits, however far


def _distance(km, unit):
    """ "12 mi" or "7 km", translated."""
    if km is None:
        return ""
    if unit == "mi":
        return (
            _("%(n)d mi") % {"n": round(km / KM_PER_MILE)}
            if km >= KM_PER_MILE / 2
            else _("under 1 mi")
        )
    return _("%(n)d km") % {"n": round(km)} if km >= 0.5 else _("under 1 km")


@require_safe
def search(request):
    """Nonprofits, volunteer days or Perks, nearest first when a city or ZIP is typed; nonprofits and days also filter by cause."""
    if not config.enabled():
        raise Http404
    market = markets.of(request)
    form = SearchForm(request.GET, market)
    cause, typed, radius = form.value("cause"), form.value("place").strip(), form.value("radius")
    what = form.value("what")
    unit, miles = form.unit, int(radius)
    origin = places.locate(market, typed) if typed else None
    radius_km = miles * (KM_PER_MILE if unit == "mi" else 1)
    if what == "days":
        found = kinds.days(market, cause, origin, radius_km)
    elif what == "perks":
        found = kinds.perks(market, origin, radius_km)
    elif origin:
        found = lookup.near(market, cause, origin, radius_km)
    else:
        found = lookup.anywhere(market, cause)
    for card in found.cards:
        card.away = _distance(card.km, unit)
    nearest = []
    if origin and not found.cards:  # an empty list still shows the closest nonprofits, any distance
        nearest = lookup.near(market, "", origin, NEAREST_KM, limit=NEAREST).cards
        for card in nearest:
            card.away = _distance(card.km, unit)
    context = {
        "form": form,
        "market": market,
        "unit": unit,
        "radius_km": radius_km,
        "what": what,
        "nearest": nearest,
        "result": found,
        "typed": typed,
        "origin": origin,
        "not_found": bool(typed) and origin is None,
        "cause": cause,
    }
    response = render(request, "nearme/search.html", context)
    patch_cache_control(response, private=True, no_store=True)
    return response


@require_http_methods(["GET", "POST"])
@manage
def causes(request, org, mine):
    """The nonprofit's team chooses up to five causes (owners and admins)."""
    if org.kind != "nonprofit":
        raise Http404
    can_edit = org_services.may_edit(mine.role)
    current = list(OrgCause.objects.filter(org=org).values_list("cause", flat=True))
    form = CausesForm(request.POST or None, initial={"causes": current})
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if form.is_valid():
            try:
                services.set_causes(org, mine.role, form.cleaned_data["causes"])
            except org_services.RuleError as error:
                form.add_error("causes", str(error))
            else:
                messages.success(request, _("Your causes are saved."))
                return redirect("nearme:causes", org=org.slug)
    return render(request, "nearme/causes.html", {"org": org, "form": form, "can_edit": can_edit})
