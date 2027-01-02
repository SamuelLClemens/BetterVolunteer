"""The brake on heavy visitors (BV-CHEAP, BV-CRAWL2): too many register pages from one visitor, or too many pages of any kind from all declared bots together, answer 429 before any database use; Google and link previews are never counted."""

import hashlib
import re
import time

from allauth.core.internal.ratelimit import get_ip
from django.conf import settings
from django.core.cache import caches
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse

HOUR = 3600
DAY = 24 * HOUR

# Every address under one register entry (the page, /removal/, /hours/, /message/) and the browse lists, in any language.
REGISTER_PATH = re.compile(r"^/(?:[a-z-]+/)?nonprofits/[^/]+/[^/]+", re.IGNORECASE)

# BV-CRAWL2: every page counts for declared bots except these, so a page added later is covered by default. Health check,
# robots.txt, sitemaps, static and media files, the installed app's own files, and the calendar subscription feed, which
# calendar apps (not crawlers) fetch under all sorts of names.
UNCOUNTED = re.compile(
    r"^/(?:health|robots\.txt|sitemap(?:-(?:pages|register)-\d+)?\.xml|favicon\.ico|manifest\.webmanifest|sw\.js"
    r"|version\.json|\.well-known/security\.txt)$"
    r"|^/(?:static|images)/"
    r"|^/(?:[a-z-]+/)?(?:offline/|calendar/[a-z]+\.ics)$",
    re.IGNORECASE,
)

# Google Search and the agents that fetch a page once because a person shared it. Whole names only: "facebook" or
# "google" alone would also let through crawlers that read the register in bulk.
WELCOME = re.compile(
    r"\b(?:googlebot|google-inspectiontool|facebookexternalhit|whatsapp|twitterbot|linkedinbot|slackbot|telegrambot|discordbot"
    r"|redditbot|pinterestbot|mastodon|iframely|embedly|viber|skypeuripreview)\b",
    re.IGNORECASE,
)

# Agents that say they are programs. CUBOT is a make of phone, so its owners are people.
DECLARED_BOT = re.compile(
    r"(?<!cu)bot|crawl|spider|slurp|indexer|googleother|externalagent|python-|curl|wget|scrapy|headless|\+http",
    re.IGNORECASE,
)


def _now():
    return time.time()


def _is_bot(agent):
    return not agent.strip() or bool(DECLARED_BOT.search(agent))


def _who(request, agent):
    """The register counter a request belongs to, its limit and its window; None when the visitor's address is unknown (never refuse a person for that)."""
    if _is_bot(agent):
        return "bots", settings.REGISTER_BOT_HITS_PER_DAY, DAY
    try:
        return f"client|{get_ip(request)}", settings.REGISTER_HITS_PER_HOUR, HOUR
    except PermissionDenied:
        return None


def _count(who, limit, window):
    """Counts one hit; 0 while within the limit, else the seconds until the window ends. The counters live in this process's memory, so counting never wakes the database."""
    if limit <= 0:
        return 0  # 0 turns this limit off
    now = int(_now())
    # A salted hash, so no visitor's address sits in memory in the clear.
    salted = f"{settings.SECRET_KEY}|register|{who}|{now // window}"
    key = hashlib.sha256(salted.encode()).hexdigest()
    counters = caches["counters"]
    counters.add(key, 0, timeout=window)
    try:
        hits = counters.incr(key)
    except ValueError:  # dropped between the two calls because the memory was full
        hits = 1
    return window - now % window if hits > limit else 0


def seconds_to_wait(request):
    """0 when the request may go on, else the seconds until the window of the limit that refused it ends. A register page counts against the register limit and, for a declared bot, against the shared allowance for all pages too."""
    if request.method == "POST":
        return 0  # a form has its own limit, and what a person typed must not be lost
    agent = request.META.get("HTTP_USER_AGENT") or ""
    if WELCOME.search(agent):
        return 0
    if REGISTER_PATH.match(request.path_info):
        counted = _who(request, agent)
        wait = _count(*counted) if counted else 0
        if wait:
            return wait
    if not _is_bot(agent) or UNCOUNTED.search(request.path_info):
        return 0
    return _count("all-bots", settings.BOT_PAGES_PER_DAY, DAY)


class HeavyVisitorMiddleware:
    """Answers 429 with Retry-After to a visitor over the limit. Right after the blocked crawlers in MIDDLEWARE: no session, no template, no query."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        wait = seconds_to_wait(request)
        if wait:
            return HttpResponse(
                "Too many pages in a short time. Please try again later.\n",
                status=429,
                content_type="text/plain; charset=utf-8",
                headers={"Retry-After": str(wait), "Cache-Control": "no-store"},
            )
        return self.get_response(request)
