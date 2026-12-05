"""WhiteNoise answers static files before the site's own middleware runs, so the Cross-Origin-Resource-Policy header that PermissionsPolicyMiddleware gives pages never reached them; this adds the same value to every static file (the framed widget and badge are pages, not static files, and keep their own cross-origin value)."""

from django.conf import settings


def add_headers(headers, path, url):
    """WHITENOISE_ADD_HEADERS_FUNCTION: one more header on each static file."""
    headers["Cross-Origin-Resource-Policy"] = settings.CROSS_ORIGIN_RESOURCE_POLICY
