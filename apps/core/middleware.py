"""Two small pieces of middleware: the Permissions-Policy header Django does not set itself (location for this site only; no camera or microphone), and the permanent redirect from the temporary run.app address to the main address (slice L4)."""

from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class PermissionsPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Permissions-Policy", settings.PERMISSIONS_POLICY)
        return response


class RunAppRedirect:
    """Every page on a run.app address answers 301 to the same path on the main address, so there is one site to find, share and sign in to (passkeys already belong to the main address). `/health` stays, because hosting and uptime checks read it where they know it. The main address is `WEBAUTHN_RP_ID`; without one (development, tests) nothing is redirected. First in MIDDLEWARE, so a plain-http request makes one hop, not two."""

    SUFFIX = ".run.app"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        main = settings.WEBAUTHN_RP_ID
        if main and request.path != "/health":
            host = request.META.get("HTTP_HOST", "").partition(":")[0].lower()
            if host.endswith(self.SUFFIX) and host != main:
                response = HttpResponsePermanentRedirect(f"https://{main}{request.get_full_path()}")
                # A wrong main address must not stick in browsers for good.
                response["Cache-Control"] = "max-age=3600"
                return response
        return self.get_response(request)
