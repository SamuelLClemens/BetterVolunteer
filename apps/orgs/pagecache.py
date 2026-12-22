"""A short memory for unclaimed nonprofit pages (BV-CHEAP): a second visitor with no cookies gets the same page from this process's memory, with no database query."""

import functools
import hashlib

from django.conf import settings
from django.core.cache import caches
from django.http import HttpResponse
from django.utils.translation import get_language

from apps.core import markets


def _key(request):
    """Everything the page depends on for a visitor with no cookies. Reading the market here also keeps the Vary header (MarketMiddleware adds it only when the market was read) on a page served from memory."""
    parts = (
        request.scheme,
        request.get_host(),
        request.path,
        get_language(),
        markets.of(request),
        settings.BV_COUNTRY,
    )
    return hashlib.sha256("\n".join(map(str, parts)).encode()).hexdigest()


def _may_use(request):
    """Only a plain visit: any cookie may mean a signed-in person or a choice the key does not hold, and a query string would let one page fill the memory."""
    return (
        settings.REGISTER_PAGE_SECONDS > 0
        and request.method == "GET"
        and not request.META.get("HTTP_COOKIE")
        and not request.META.get("QUERY_STRING")
    )


def _may_keep(request, response):
    """Only a full page that sets no cookie and holds no form token (a token belongs to one visitor)."""
    return (
        response.status_code == 200
        and not response.streaming
        and not response.cookies
        and not request.META.get("CSRF_COOKIE_NEEDS_UPDATE")
    )


def remembered(view):
    """Serve a view's page from memory for REGISTER_PAGE_SECONDS. A claim or a hidden detail can therefore show that much later to a visitor with no cookies."""

    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        if not _may_use(request):
            return view(request, *args, **kwargs)
        pages, key = caches["pages"], _key(request)
        kept = pages.get(key)
        if kept is not None:
            content, headers = kept
            return HttpResponse(content, headers=headers)
        response = view(request, *args, **kwargs)
        if _may_keep(request, response):
            pages.set(
                key, (response.content, dict(response.items())), settings.REGISTER_PAGE_SECONDS
            )
        return response

    return wrapper
