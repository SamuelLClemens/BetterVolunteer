"""Unclaimed nonprofit pages (G1): search the loaded registers, and a page for each register entry with the one action "I work here", which opens the claim at /o/new/."""

from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_safe

from apps.core import markets

from . import door
from .enrich import show
from .models import COUNTRIES
from .pagecache import remembered
from .registry import listing


def unlisted(response):
    """Unclaimed pages are not for search engines until the nonprofit claims its page (founder's decision 2026-10-27)."""
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def claim_url(country, number):
    """The claim: the registration form with this organization's number, name and city filled in."""
    query = urlencode({"kind": "nonprofit", "country": country, "number": number})
    return f"{reverse('orgs:new')}?{query}"


@require_safe
def find(request):
    """Search by name (any language the register gives) or by register number, in the visitor's market only (slice L5a, M1): a `country` in the address is ignored, and a market whose register is not loaded finds nothing."""
    market = markets.of(request)
    codes = [adapter.country for adapter in listing.countries()]
    choices = [(code, label) for code, label in COUNTRIES if code == market and code in codes]
    country = market if choices else ""
    text = " ".join(request.GET.get("q", "").split())
    searched = bool(text)
    results, slow = [], False
    if searched:
        try:
            results = listing.search(country, text)
        except listing.Slow:
            slow = True
    context = {
        "countries": choices,
        "places": door.places(request),
        "country": country,
        "q": text,
        "searched": searched,
        "too_short": searched and len(text) < listing.MIN_CHARS,
        "slow": slow,
        "results": results[: listing.PAGE],
        "more": len(results) > listing.PAGE,
        "claim_new": f"{reverse('orgs:new')}?kind=nonprofit&country={market}",
    }
    return unlisted(render(request, "orgs/find.html", context))


@require_safe
@remembered
def listed(request, country, number):
    """A register entry that nobody has claimed. A claimed one sends people to its own page; a number that is not an active entry is a 404."""
    found = listing.lookup(country, number)
    if found is None:
        raise Http404
    adapter, match = found
    country, identifier = adapter.country, match.identifier
    claimed, org = listing.state(country, identifier)
    if org is not None:
        return redirect(org)
    rich = show.view(show.row_for(country, identifier, open_fetch=True, name=match.name))
    context = {
        "rich": rich,
        "noindex": not show.indexable(rich),
        "match": match,
        "adapter": adapter,
        "masked": adapter.mask(identifier),
        "public": match.public,
        "waiting": claimed == "waiting",
        "claim_url": claim_url(country, identifier),
        "removal_url": reverse("orgs:removal", args=[country, identifier]) if rich else "",
        "hours_url": reverse("hours:self_report", args=[country, identifier]),
    }
    response = render(request, "orgs/listed.html", context)
    return response if show.indexable(rich) else unlisted(response)
