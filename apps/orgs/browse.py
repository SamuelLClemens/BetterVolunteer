"""Browse pages (L7): the loaded registers by state or district, then city, then the organizations of one city, 50 to a page with the counts. Three taps from /nonprofits/<country>/browse/ reach any listed organization; the pages are noindex."""

from math import ceil

from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_safe

from apps.core import markets

from .listed import unlisted
from .models import COUNTRIES
from .registry import browse as register
from .registry import listing
from .registry.regions import UNKNOWN, letter_region

JUMP_FROM = 50  # a city list longer than this gets the row of first letters


def _href(country, **query):
    base = reverse("orgs:browse", args=[country])
    return f"{base}?{urlencode(query)}" if query else base


def _page_number(request):
    try:
        return max(1, int(request.GET.get("page", "1")))
    except ValueError:
        return 1


def _pager(country, region, city, page, pages):
    """Links to the first page, the last and the two either side of this one, with a gap where pages are left out."""
    shown = sorted({1, pages, *range(max(1, page - 2), min(pages, page + 2) + 1)})
    out, last = [], 0
    for number in shown:
        if number - last > 1:
            out.append({"gap": True})
        query = {"region": region, "city": city, **({"page": number} if number > 1 else {})}
        out.append({"n": number, "url": _href(country, **query), "current": number == page})
        last = number
    return out


def _letters(country, region, places):
    """The cities grouped under their first letter, each with its link, for a long list; `places` are already in name order."""
    groups = {}
    for place in places:
        letter = letter_region(place.label) if place.label else UNKNOWN
        groups.setdefault(letter, []).append(
            {
                "label": place.label or _("No city given"),
                "count": place.count,
                "url": _href(country, region=region, city=place.key),
            }
        )
    return [{"letter": key, "places": found} for key, found in groups.items()]


@require_safe
def start(request):
    """/nonprofits/browse/: on to the browse page of the visitor's market (or the first loaded country)."""
    codes = [adapter.country for adapter in listing.countries()]
    if not codes:
        raise Http404
    market = markets.of(request)
    response = redirect("orgs:browse", country=market if market in codes else codes[0])
    return unlisted(response)


@require_safe
def browse(request, country):
    """One browse page: the regions of a country, the cities of a region (?region=), or the organizations of a city (?region=&city=&page=)."""
    adapters = {adapter.country: adapter for adapter in listing.countries()}
    country = country.upper()
    if country not in adapters:
        raise Http404
    adapter = adapters[country]
    names = {code: str(label) for code, label in COUNTRIES}
    summary = register.regions(country)
    region = request.GET.get("region", "")
    has_city = "city" in request.GET
    context = {
        "country": country,
        "country_name": names.get(country, country),
        "switch": [
            {"code": code, "name": names.get(code, code), "url": _href(code)}
            for code in adapters
            if code != country
        ],
        "total": summary["total"],
        "sources": adapter.source_names,
        "find_url": f"{reverse('orgs:find')}?country={country}",
        "level": "regions",
        "trail": [],
    }
    if not region:
        context["places"] = [
            {
                "label": place.label if place.key != UNKNOWN else _("Not given"),
                "count": place.count,
                "url": _href(country, region=place.key),
            }
            for place in summary["places"]
        ]
        return unlisted(render(request, "orgs/browse.html", context))
    places = register.cities(country, region)
    if places is None:
        raise Http404
    shown = next(place for place in summary["places"] if place.key == region)
    region_label = shown.label if region != UNKNOWN else _("Not given")
    context["region_label"] = region_label
    context["trail"] = [{"label": context["country_name"], "url": _href(country)}]
    if not has_city:
        context["level"] = "cities"
        context["count"] = shown.count
        context["groups"] = _letters(country, region, places)
        context["jump"] = len(places) > JUMP_FROM
        return unlisted(render(request, "orgs/browse.html", context))
    city = request.GET.get("city", "")
    current = next((place for place in places if place.key == city), None)
    if current is None:
        raise Http404
    pages = max(1, ceil(current.count / register.PAGE))
    page = min(_page_number(request), pages)
    slow, entries = False, []
    try:
        entries = register.organizations(country, city, page)
    except listing.Slow:
        slow = True
    context["trail"].append({"label": region_label, "url": _href(country, region=region)})
    context["level"] = "organizations"
    context["city_label"] = current.label or _("No city given")
    context["count"] = current.count
    context["entries"] = entries
    context["slow"] = slow
    context["first"] = (page - 1) * register.PAGE + 1
    context["last"] = (page - 1) * register.PAGE + len(entries)
    context["pager"] = _pager(country, region, city, page, pages) if pages > 1 else []
    context["previous_url"] = (
        _href(country, region=region, city=city, **({"page": page - 1} if page > 2 else {}))
        if page > 1
        else ""
    )
    context["next_url"] = (
        _href(country, region=region, city=city, page=page + 1) if page < pages else ""
    )
    return unlisted(render(request, "orgs/browse.html", context))
