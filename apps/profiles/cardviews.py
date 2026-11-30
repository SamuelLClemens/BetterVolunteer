"""The link-preview picture of a public profile (slice C10b): `/u/<handle>/card.png`. It always answers as a visitor who is not signed in, so what it shows is what the link shows everyone; a profile no visitor may open, an unknown handle and a switched-off card are the same empty 404."""

import hashlib

from django.contrib.auth.models import AnonymousUser
from django.http import Http404, HttpResponse, HttpResponseNotModified
from django.views.decorators.http import require_safe

from . import card, sections, services, shareconfig


@require_safe
def image(request, handle):
    """The card as a PNG for what a visitor may see of this profile: its level and verified hours, each only if Public. Nothing is stored; the ETag lets a crawler ask again cheaply."""
    visitor = AnonymousUser()
    profile = services.find(handle) if shareconfig.card_enabled() else None
    found = sections.items(profile) if profile is not None else None
    if profile is None or not services.can_view(visitor, profile, found):
        raise Http404
    public = sections.visible(visitor, profile, found)
    view = services.build(profile, public & {sections.LEVEL, sections.STATS})
    picture = card.render(view.standing, view.stats.hours if view.stats else None)
    etag = f'"{hashlib.sha256(picture).hexdigest()[:24]}"'
    if request.headers.get("If-None-Match") == etag:
        response = HttpResponseNotModified()
    else:
        response = HttpResponse(picture, content_type="image/png")
        response["Content-Disposition"] = "inline"  # no file name in any header
    response["ETag"] = etag
    response["Cache-Control"] = (
        "no-cache"  # a copy is kept, but asked about each time: going private takes effect at once
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
