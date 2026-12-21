"""Core views: the health check used by hosting and uptime monitors, the web app manifest (home-screen name, identity and icons), robots.txt and the sitemap, the country switch, the branded 404 handler and the staff-only style guide."""

import logging
import sys
from functools import wraps

from django.contrib.auth.models import AnonymousUser
from django.db.utils import InterfaceError, OperationalError
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse, translate_url
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe
from django.views.defaults import page_not_found
from django.views.defaults import server_error as default_server_error

from . import bridge, crawlers, markets, seo
from . import countries as countries_page
from . import sitemap as sitemap_pages
from . import styleguide as guide

logger = logging.getLogger(__name__)


@require_safe
def health(request):
    return HttpResponse("ok", content_type="text/plain")


@require_safe
@cache_control(public=True, max_age=86400)
def favicon(request):
    """/favicon.ico, which browsers and crawlers ask for without reading the page: sent on to the hashed logo the page head names."""
    return redirect(static("core/img/logo-interim-96.png"))


@require_safe
@cache_control(public=True, max_age=86400)
def manifest(request):
    """What a saved home-screen shortcut is called and shows, whichever page was open when it was saved. The icon addresses are the hashed static files, so a new logo reaches phones."""
    data = {
        "name": "Better Volunteer",
        "short_name": "Better Volunteer",
        "description": "A network of volunteers, nonprofits and businesses empowering community service",
        "id": "/",  # the identity of every copy saved before this key existed (its start address was always "/"): never change it
        "lang": "en",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "theme_color": "#f6fafa",
        "background_color": "#ffffff",
        "icons": [
            {
                "src": static(f"core/img/icon-{size}.png"),
                "sizes": f"{size}x{size}",
                "type": "image/png",
            }
            for size in (192, 512)
        ]
        + [  # a full-bleed version for the round and squircle masks of Android (the logo sits inside the safe middle)
            {
                "src": static("core/img/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            }
        ],
    }
    return JsonResponse(
        data, content_type="application/manifest+json", json_dumps_params={"indent": 2}
    )


@require_safe
@cache_control(public=True, max_age=3600)
def robots(request):
    """What search engines may not read (the lines are in `seo.disallowed()`), the crawlers kept out of everything (`crawlers.BLOCKED_AGENTS`, which the middleware also turns away) and where the sitemap is. Everything else is open."""
    lines = [
        "User-agent: *",
        *(f"Allow: {path}" for path in seo.allowed()),
        *(f"Disallow: {path}" for path in seo.disallowed()),
    ]
    for agent in crawlers.BLOCKED_AGENTS:
        lines += ["", f"User-agent: {agent}", "Disallow: /"]
    lines += ["", f"Sitemap: {seo.origin(request)}/sitemap.xml"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_safe
@cache_control(public=True, max_age=3600)
def sitemap(request):
    """Every public page in the live languages, with its other-language versions: one file while they fit in one, else the index of the numbered files (`sitemap.py`, slice L4b)."""
    return HttpResponse(
        sitemap_pages.render(seo.origin(request)), content_type="application/xml; charset=utf-8"
    )


@require_safe
@cache_control(public=True, max_age=3600)
def sitemap_file(request, family, number):
    """One numbered file of the sitemap (`/sitemap-pages-N.xml`, `/sitemap-register-N.xml`); a number with nothing to list answers 404."""
    body = sitemap_pages.render_child(seo.origin(request), family, int(number))
    if body is None:
        raise Http404
    return HttpResponse(body, content_type="application/xml; charset=utf-8")


def not_found(request, exception, template_name="404.html"):
    """The branded 404 page (`handler404`). The request is marked so that the shell leaves out what depends on the missing address (language links, the way back after Log in): every refusal then looks the same and nothing of the address is echoed."""
    request._bv_not_found = True
    return page_not_found(request, exception, template_name)


def database_is_down(error):
    """True when `error`, or the error it was raised from, is the database refusing or dropping a connection (BV-MENU-FIX)."""
    seen = set()
    while error is not None and id(error) not in seen:
        if isinstance(error, (OperationalError, InterfaceError)):
            return True
        seen.add(id(error))
        error = error.__cause__ or error.__context__
    return False


def server_error(request):
    """The 500 handler (`handler500`). A page that needs the database while it does not answer used to end in a bare error page with no menu, so every tab that reads data looked dead. That case now answers 503 with a short explanation inside the normal site shell (so the menu still works) and `Retry-After`; any other crash keeps the plain 500 page, which needs no database."""
    if not database_is_down(sys.exc_info()[1]):
        return default_server_error(request)
    try:
        request.user = AnonymousUser()  # the signed-in person's own lookup is a query too
        response = render(request, "core/unavailable.html", status=503)
    except (
        Exception
    ):  # the shell itself needs something that is down: the plain page, which needs nothing
        logger.warning("The paused page could not use the site shell", exc_info=True)
        return default_server_error(request)
    response["Retry-After"] = "120"
    response["Cache-Control"] = "no-store"
    return response


@require_safe
def countries(request):
    """The Countries page (slice CS4): the countries Better Volunteer runs in, each with its own site, and a way to ask for another."""
    if markets.single():  # BV-CTRY1: a one-country site shows the other country only on the map at the bottom of Settings
        return redirect("accounts:settings")
    entries = countries_page.entries(request)
    context = {
        "entries": entries,
        "ask_url": countries_page.ask_url(),
        "world": countries_page.world(entries),
    }
    return render(request, "core/countries.html", context)


@require_safe
@never_cache
def styleguide(request):
    """Every design-system part in light, dark, left-to-right and right-to-left; staff only (anyone else gets a 404)."""
    if not request.user.is_staff:
        raise Http404
    context = {
        "swatches": guide.swatches(),
        "tables": guide.contrast_tables(),
        "icons": guide.icons(),
        "scripts": guide.SCRIPTS,
        "panels": guide.panels(),
    }
    response = render(request, "core/styleguide.html", context)
    response["X-Robots-Tag"] = "noindex"
    return response


def _gone_with_door_only(view):
    """Package E: once door_only is on the switch is gone, so its address answers 404 to every method (a read-only check can see it). The URL map is built at start-up, so a data switch cannot remove the entry itself."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if bridge.door_only():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


@_gone_with_door_only
@csrf_exempt  # A preference, not an account action: nothing here can be forged for gain, and a token would put a second cookie on every visitor's first page.
@require_POST
@never_cache
def market(request):
    """The country switch (slice L5a): the visitor's explicit choice of Israel or the United States is kept in the functional cookie `bv_market` (the only place it is written); `auto` removes it again. They return to the page they were on, in the same language when the new market offers it live, otherwise in the market's default language. Anything else changes nothing."""
    target = request.POST.get("next", "")
    safe = target.startswith("/") and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    target = target if safe else reverse("pages:home")
    choice = request.POST.get("market", "")
    if (
        markets.instance()
    ):  # CS1: an instance is one country; the switch changes nothing and sets no cookie
        response = redirect(target)
    elif choice == markets.AUTO:
        response = redirect(target)
        response.delete_cookie(markets.COOKIE, samesite="Lax")
    elif choice in markets.MARKETS:
        current = translation.get_language_from_path(target) or translation.get_language()
        if current not in markets.live_in(choice):
            # The address only resolves in the language it is written in.
            with translation.override(current):
                target = translate_url(target, markets.default_language(choice))
        response = redirect(target)
        response.set_cookie(markets.COOKIE, choice, **markets.cookie_settings())
    else:
        response = redirect(target)
    return response
