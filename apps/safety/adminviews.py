"""The admin's own way to look at a reported image (E3a): the only place staff see a member's image, and only an image somebody reported. It is not `/images/<key>/`, which stays closed to staff."""

from django.http import FileResponse, Http404

from apps.media import services as media


def image_response(image):
    """The reported image's bytes for a signed-in staff member, never cached, or a 404 (no image, removed, or private storage not set up)."""
    if image is None or not media.enabled():
        raise Http404
    try:
        handle = media.open(image)
    except FileNotFoundError as error:
        raise Http404 from error
    response = FileResponse(handle, content_type="image/jpeg")
    response["Content-Disposition"] = "inline"
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
