"""Views of the installable app (slice F1): the service worker, the release number, the offline page and the member's offline card."""

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from . import installable, release


def _fresh(response):
    """Never kept by a browser or a shared cache: the worker and the release number must always be asked for."""
    response["Cache-Control"] = "no-cache, max-age=0, must-revalidate"
    return response


@require_safe
def service_worker(request):
    """/sw.js: the worker's source with this release in it, from the site's own root so its scope is the whole site. Its bytes change with every shipped file, which is how a browser finds an update."""
    source = release.service_worker_source(installable.precache())
    response = HttpResponse(source, content_type="text/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    return _fresh(response)


@require_safe
def version(request):
    """/version.json: the release this server runs, for the page's check when someone returns to the app."""
    return _fresh(JsonResponse({"release": release.version()}))


@require_safe
def offline(request):
    """The page the service worker shows when the network fails: the same for everyone (it reads no account), so it is safe to keep. The member's card is read from their own device by core/offline.js."""
    response = render(request, "core/offline.html", {"card_key": installable.CARD_KEY})
    response["X-Robots-Tag"] = "noindex"
    return _fresh(response)


@require_safe
def card(request):
    """The signed-in member's next volunteer day, for their device to keep. Private to the member and never cached in between."""
    if not installable.card_enabled() or not request.user.is_authenticated:
        return _no_store(JsonResponse({"card": None, "enabled": False}, status=403))
    return _no_store(JsonResponse({"card": installable.card(request.user), "enabled": True}))


def _no_store(response):
    response["Cache-Control"] = "private, no-store"
    response["Vary"] = "Cookie"
    return response
