"""The brake on heavy visitors (BV-CHEAP): too many register pages from one visitor, or from all declared bots together, answer 429 before any database use; Google and link previews are never counted."""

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


def _who(request, agent):
    """The counter a request belongs to, its limit and its window; None when the visitor's address is unknown (never refuse a person for that)."""
    if not agent.strip() or DECLARED_BOT.search(agent):
        return "bots", settings.REGISTER_BOT_HITS_PER_DAY, DAY
    try:
        return f"client|{get_ip(request)}", settings.REGISTER_HITS_PER_HOUR, HOUR
    except PermissionDenied:
        return None


def seconds_to_wait(request):
    """0 when the request may go on, else the seconds until the visitor's window ends. The counters live in this process's memory, so counting never wakes the database."""
    if request.method == "POST" or not REGISTER_PATH.match(request.path_info):
        return 0  # a form has its own limit, and what a person typed must not be lost
    agent = request.META.get("HTTP_USER_AGENT") or ""
    if WELCOME.search(agent):
        return 0
    counted = _who(request, agent)
    if counted is None:
        return 0
    who, limit, window = counted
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
