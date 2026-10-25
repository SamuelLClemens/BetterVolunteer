"""Core views: the health check used by hosting and uptime monitors, and the staff-only style guide."""

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from . import styleguide as guide


@require_safe
def health(request):
    return HttpResponse("ok", content_type="text/plain")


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
