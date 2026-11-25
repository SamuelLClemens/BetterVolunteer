"""The public Get help search page (slice NP3; legal item 91 (b), OFF): needs and areas as plain links, language and accessibility in one small form, results grouped by area, and the country's crisis lines at the top of every state of the page. It works signed out, sets no cookie, counts no visit and writes nothing; its answers are never cached, never indexed and send no referrer."""

from django.http import Http404
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.core import markets

from . import config, search

SEARCH_FIELDS = ("need", "metro", "language", "access")


def crisis(country):
    """The country's lines, in the reader's language: the page never opens without them."""
    return [
        {"name": _(line.name), "number": line.number, "tel": line.tel, "what": _(line.what)}
        for line in config.settings().lines_for(country)
    ]


def _areas(query, result):
    """A link for each area that has a match, with its count. The area the visitor chose stays among them even when this need has no match there (count 0), so "All areas" is always one tap away."""
    areas = [
        {
            "id": metro.id,
            "name": metro.name,
            "count": count,
            "href": search.address(query, metro=metro.id),
            "active": query.metro == metro.id,
        }
        for metro, count in (result.chips if result else ())
    ]
    chosen = result.chosen if result else None
    if chosen and not any(area["id"] == chosen.id for area in areas):
        areas.append(
            {
                "id": chosen.id,
                "name": chosen.name,
                "count": 0,
                "href": search.address(query, metro=chosen.id),
                "active": True,
            }
        )
    return areas


def _choices(query, result, searched):
    """Everything the page's links and form need: a link for each need and area that keeps the other choices."""
    current = config.settings()
    return {
        "needs": [
            {
                "label": _(item.label),
                "href": search.address(query, need=item.key),
                "active": query.need == item.key,
            }
            for item in current.needs
        ],
        "any_need": {
            "href": search.address(query, need=""),
            "active": searched and not query.need,
        },
        "areas": _areas(query, result),
        "all_areas": search.address(query, metro=""),
        "languages": [
            {"key": item.key, "label": _(item.label), "selected": query.language == item.key}
            for item in current.languages
        ],
        "marks": [
            {"key": item.key, "label": _(item.label), "checked": item.key in query.access}
            for item in current.access
        ],
    }


@require_safe
@never_cache
def search_page(request):
    country = markets.of(request)
    if not config.settings().search_for(country):
        raise Http404
    query = search.parse(request.GET, country)
    searched = any(name in request.GET for name in SEARCH_FIELDS)
    result = search.run(query) if searched else None
    response = render(
        request,
        "gethelp/search.html",
        {
            "crisis": crisis(country),
            "query": query,
            "searched": searched,
            "result": result,
            "more_open": bool(query.language or query.access),
            **_choices(query, result, searched),
        },
    )
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex"
    return response
