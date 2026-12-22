"""Crawlers kept out before any database use: a named crawler that ignores robots.txt and reads the public register around the clock answers 403 at once, and robots.txt names it too (incident of 2026-11, docs/INCIDENT-2026-11-NEON-QUOTA.md)."""

from django.http import HttpResponse

# Lower-case parts of a user agent. Only a crawler that proved it ignores robots.txt belongs here. `facebookexternalhit`
# (the link preview when someone shares a page on Facebook or WhatsApp) is a different agent and is never listed.
# `meta-webindexer` (2026-12): opened addresses that robots.txt closes to every crawler, in bulk.
BLOCKED_AGENTS = ("meta-externalagent", "meta-webindexer")


def is_blocked(user_agent):
    """Whether this user agent string names a blocked crawler (case does not matter)."""
    lowered = (user_agent or "").lower()
    return any(name in lowered for name in BLOCKED_AGENTS)


class BlockedCrawlerMiddleware:
    """Answers 403 to a blocked crawler on every address except /robots.txt (which it may still read, so it can learn the rule). Second in MIDDLEWARE: no session, no language, no query, so a flood of requests costs the database nothing, and the database is what the free plan's compute limit meters."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path != "/robots.txt" and is_blocked(request.META.get("HTTP_USER_AGENT")):
            return HttpResponse(
                "This crawler is not welcome here. See /robots.txt.\n",
                status=403,
                content_type="text/plain; charset=utf-8",
            )
        return self.get_response(request)
