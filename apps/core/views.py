"""Core views: the health check used by hosting and uptime monitors, the web app manifest (home-screen name and icons), the branded 404 handler and the staff-only style guide."""

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.http import require_safe
from django.views.defaults import page_not_found

from . import styleguide as guide


@require_safe
def health(request):
    return HttpResponse("ok", content_type="text/plain")


@require_safe
@cache_control(public=True, max_age=86400)
def manifest(request):
    """What a saved home-screen shortcut is called and shows, whichever page was open when it was saved. The icon addresses are the hashed static files, so a new logo reaches phones."""
    data = {
        "name": "Better Volunteer",
        "short_name": "Better Volunteer",
        "description": "A network of volunteers, nonprofits and businesses empowering community service",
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
        ],
    }
    return JsonResponse(
        data, content_type="application/manifest+json", json_dumps_params={"indent": 2}
    )


def not_found(request, exception, template_name="404.html"):
    """The branded 404 page (`handler404`). The request is marked so that the shell leaves out what depends on the missing address (language links, the way back after Log in): every refusal then looks the same and nothing of the address is echoed."""
    request._bv_not_found = True
    return page_not_found(request, exception, template_name)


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
