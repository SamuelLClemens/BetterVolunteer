"""The shared password in front of the online test website (SB1b): every path but /health asks for it with the browser's own sign-in box (HTTP Basic; any name, the password from Secret Manager), compared in constant time, over HTTPS only. Without SANDBOX_PASSWORD (the local sandbox) it lets everything through, unless debug is off, when it shuts the site instead."""

import base64
import binascii
import hashlib
import hmac

from django.conf import settings
from django.http import HttpResponse, HttpResponsePermanentRedirect

REALM = "Better Volunteer test site"
OPEN_PATHS = frozenset({"/health"})  # Cloud Run and the smoke test read it; it says only "ok"


def _digest(value):
    # Both sides are hashed first, so the comparison takes the same time whatever the length of the guess.
    return hashlib.sha256(value).digest()


def password_ok(header, password):
    """True when the Authorization header is Basic and carries this password (the name before the colon is ignored)."""
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic" or not encoded.strip():
        return False
    try:
        decoded = base64.b64decode(encoded.strip(), validate=True)
    except (binascii.Error, ValueError):
        return False
    _, colon, given = decoded.partition(b":")
    if not colon:
        return False
    return hmac.compare_digest(_digest(given), _digest(password.encode("utf-8")))


def _plain(text, status):
    response = HttpResponse(text, status=status, content_type="text/plain; charset=utf-8")
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response


def challenge():
    response = _plain("This test website needs its password.\n", 401)
    response["WWW-Authenticate"] = f'Basic realm="{REALM}", charset="UTF-8"'
    return response


class SharedPasswordMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        password = getattr(settings, "SANDBOX_PASSWORD", "")
        if request.path in OPEN_PATHS:
            return self.get_response(request)
        if not password:
            if settings.DEBUG:
                return self.get_response(request)  # the local sandbox on this computer
            return _plain("This test website is shut: it has no password.\n", 503)
        # The password never travels over plain http: ask again on https first.
        if getattr(settings, "SECURE_SSL_REDIRECT", False) and not request.is_secure():
            return HttpResponsePermanentRedirect(
                request.build_absolute_uri().replace("http://", "https://", 1)
            )
        if not password_ok(request.META.get("HTTP_AUTHORIZATION", ""), password):
            return challenge()
        request.META.pop("HTTP_AUTHORIZATION", None)  # nothing after this point sees the password
        return self.get_response(request)
