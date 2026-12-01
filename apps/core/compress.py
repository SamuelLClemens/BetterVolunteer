"""Page compression (package C): Django's gzip middleware, used only where the security review allows it (see docs of the pull request): public pages for a visitor with no session, never a page that carries a link token or a sign-in, account or admin step."""

from django.conf import settings
from django.middleware.gzip import GZipMiddleware

# Text types worth compressing; images, PDFs and downloads are already compact or are not pages.
TEXT_TYPES = (
    "text/html",
    "text/plain",
    "text/css",
    "text/javascript",
    "application/json",
    "application/xml",
    "text/xml",
    "image/svg+xml",
)
# Pages that hold a sign-in, account, staff or one-time step are never compressed.
SECRET_SEGMENTS = {
    "accounts",
    "account",
    "admin",
    "login",
    "logout",
    "join",
    "link",
    "signup",
    "mfa",
    "settings",
    "delete",
}


def may_compress(request, response):
    """True only for a public page: a read, no session cookie, no link token in the address, not an account or staff step, a text type."""
    if request.method not in ("GET", "HEAD") or response.status_code != 200:
        return False
    if request.COOKIES.get(settings.SESSION_COOKIE_NAME):
        return False
    if response.has_header("Content-Disposition"):
        return False
    if response.get("Content-Type", "").split(";")[0].strip().lower() not in TEXT_TYPES:
        return False
    if SECRET_SEGMENTS & {part.lower() for part in request.path.split("/") if part}:
        return False
    match = getattr(request, "resolver_match", None)
    if match is not None and any("token" in key for key in match.kwargs):
        return False
    return True


class GuardedGZipMiddleware(GZipMiddleware):
    """Django's GZipMiddleware (it also adds a random-length gzip header against length guessing, `max_random_bytes`) behind `may_compress`. Placed just after WhiteNoise, which serves static files already compressed."""

    def process_response(self, request, response):
        if not may_compress(request, response):
            return response
        return super().process_response(request, response)
