"""Serves a stored image through our own domain (E1): the bytes are streamed from private storage, so `img-src` stays 'self' and no address ever points at the bucket."""

from django.http import FileResponse, HttpResponseNotFound, HttpResponseNotModified
from django.views.decorators.http import require_safe

from . import services


@require_safe
def image(request, key):
    """The image at `/images/<key>/` for the owner, or for whoever a registered rule for its kind allows. Every other case, whatever the reason, is the same empty 404 (a branded page would be built for every missing picture)."""
    found = services.find(key, request.user)
    if found is None:
        return HttpResponseNotFound()
    etag = f'"{found.key}"'  # the key is random and changes with every new file, so it names these bytes exactly
    if request.headers.get("If-None-Match") == etag:
        response = HttpResponseNotModified()
    else:
        try:
            handle = services.open(found)
        except FileNotFoundError:
            return HttpResponseNotFound()
        response = FileResponse(handle, content_type="image/jpeg")
        response["Content-Disposition"] = "inline"  # no file name in any header
    response["ETag"] = etag
    response["Cache-Control"] = (
        "private, no-cache"  # a browser may keep it, a shared cache never; it must ask again
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
