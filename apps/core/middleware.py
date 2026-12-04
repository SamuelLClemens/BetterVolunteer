"""Small pieces of middleware: the Permissions-Policy and Cross-Origin-Resource-Policy headers Django does not set itself (location for this site only; no camera or microphone), the permanent redirect from the temporary run.app address to the main address (slice L4), and the language and market pieces of slice L5a: a visitor with no language in the address is sent to a live language only, pages vary by the market's cookie and the browser's language, and a draft language answers noindex."""

from django.conf import settings
from django.http import HttpResponsePermanentRedirect
from django.middleware.locale import LocaleMiddleware
from django.utils import translation
from django.utils.cache import patch_vary_headers

from . import languages, markets


class PermissionsPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Permissions-Policy", settings.PERMISSIONS_POLICY)
        # Other sites may not load our pages or files as subresources; a view that is meant to be framed or embedded sets its own value first.
        response.setdefault("Cross-Origin-Resource-Policy", settings.CROSS_ORIGIN_RESOURCE_POLICY)
        return response


class RunAppRedirect:
    """Every page on a run.app address answers 301 to the same path on the main address, so there is one site to find, share and sign in to (passkeys already belong to the main address). `/health` stays, because hosting and uptime checks read it where they know it. A tagged-revision address (`<tag>---...run.app`, SR3) is not redirected, so the deploy can test a revision before it takes traffic. The main address is `SITE_HOST` (the Israeli instance's own host, slice CS2) or else `WEBAUTHN_RP_ID`; without one (development, tests) nothing is redirected. First in MIDDLEWARE, so a plain-http request makes one hop, not two."""

    SUFFIX = ".run.app"
    # SR3: Cloud Run gives a tagged revision its own address, `<tag>---<service address>`. The deploy tags the new revision, tests it there with smoke.py before any traffic moves, and the tagged address must answer for itself; it is let through only where ALLOWED_HOSTS names it, which the deploy does for that one tag.
    TAG_MARK = "---"

    @classmethod
    def is_tagged(cls, host):
        return cls.TAG_MARK in host.partition(".")[0]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # CS2: this instance's own host (BV_SITE_HOST), else the main address
        main = settings.SITE_HOST or settings.WEBAUTHN_RP_ID
        if main and request.path != "/health":
            host = request.META.get("HTTP_HOST", "").partition(":")[0].lower()
            if host.endswith(self.SUFFIX) and host != main and not self.is_tagged(host):
                response = HttpResponsePermanentRedirect(f"https://{main}{request.get_full_path()}")
                # A wrong main address must not stick in browsers for good.
                response["Cache-Control"] = "max-age=3600"
                return response
        return self.get_response(request)


class LiveLocaleMiddleware(LocaleMiddleware):
    """Django's language middleware, except that a language is never guessed for a visitor unless it is live (docs/LAUNCH.md D3). The address decides when it names a language (a draft language is reached that way); otherwise `markets.bare_language`: the first live language of the browser's list, then the market's default, except on a deploy whose market lets its default stand in as a draft (the Israeli site reads Hebrew first). Everything else, including the redirect from an address with no language, is Django's."""

    def process_request(self, request):
        code = translation.get_language_from_path(request.path_info)
        translation.activate(code or markets.bare_language(request))
        request.LANGUAGE_CODE = translation.get_language()


class MarketMiddleware:
    """A page that read the market varies by the cookie and the browser's language, so no shared cache serves one market's page to the other. A page in a draft language is asked to stay out of search (`noindex` in the header; the page head says it too), and robots.txt does not forbid crawling it, so the engine can read that."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if hasattr(request, "_bv_market"):
            patch_vary_headers(response, ("Cookie", "Accept-Language"))
        if languages.draft_in(request.path_info):
            response.headers.setdefault("X-Robots-Tag", "noindex")
        return response
