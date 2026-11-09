"""The visit counter: GoatCounter's script on a short list of fixed public pages, for visitors who are not signed in, and only on the addresses the founder's file names (slice: analytics; values in data/analytics.json, DRAFT)."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.utils.csp import build_policy

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "analytics.json"

# The pages that count a visit, by URL name (docs/SITEMAP.md). Only fixed pages with no search, no account and no secret in the
# address belong here. `pages:about` is listed for when that page is built. Never add a name whose route has a `<token>`, `<code>`,
# `<key>` or `<id>`, or a page that asks for a sign-in: tests/test_analytics_urls.py fails the build if one is added.
COUNTED = frozenset(
    {
        "pages:home",
        "pages:nonprofits",
        "pages:businesses",
        "pages:levels",
        "pages:plans",
        "pages:about",
        "pages:privacy",
        "waitlist:join",
    }
)


@dataclass(frozen=True)
class Counter:
    endpoint: str  # where GoatCounter wants the visit signal, https
    hosts: frozenset  # the addresses this site is counted on

    @property
    def origin(self):
        """The one address a counted page's policy lets the browser contact."""
        parts = urlsplit(self.endpoint)
        return f"{parts.scheme}://{parts.netloc}"


@cache
def counter():
    """The founder's settings, or None when the file is missing or unreadable, switched off, or names an address that is not https: a counter that cannot be read stays off and never takes a page down."""
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        if data.get("enabled") is not True:
            return None
        endpoint, hosts = data["endpoint"], data["hosts"]
        if urlsplit(endpoint).scheme != "https" or not urlsplit(endpoint).netloc:
            raise ValueError("endpoint must be an https address")
        if not isinstance(hosts, list) or not all(isinstance(host, str) for host in hosts):
            raise ValueError("hosts must be a list of names")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        logger.warning("Visit counter settings could not be used: counter off", exc_info=True)
        return None
    return Counter(endpoint=endpoint, hosts=frozenset(host.lower() for host in hosts))


@dataclass(frozen=True)
class Counting:
    """What the page's two script tags need, and what its policy must allow."""

    endpoint: str
    options: str  # count.js settings as JSON: no count on load (our guard counts), no click events, this exact path
    origin: str


def counting(request):
    """This request's counter settings, or None when it must not count: not one of the fixed pages, not a plain page view, a signed-in visitor, or an address the founder's file does not name. The path is the page's own address, never its query string."""
    found = counter()
    match = request.resolver_match
    if found is None or match is None or match.view_name not in COUNTED:
        return None
    if request.method not in ("GET", "HEAD") or request.user.is_authenticated:
        return None
    if request.get_host().partition(":")[0].lower() not in found.hosts:
        return None
    options = {"no_onload": True, "no_events": True, "path": request.path}
    return Counting(
        endpoint=found.endpoint,
        options=json.dumps(options, separators=(",", ":")),
        origin=found.origin,
    )


def widened(origin):
    """The site's policy with one more address allowed for the visit signal: `connect-src` only, nothing else."""
    policy = dict(settings.SECURE_CSP)
    policy["connect-src"] = [*policy["connect-src"], origin]
    return policy


class CounterMiddleware:
    """Decides once per request whether the page counts (`request.analytics`, read by `core/_counter.html`) and, for a page that does, widens its Content-Security-Policy by the counter's address. Every other page keeps the site's policy byte for byte. After the policy middleware in MIDDLEWARE, so the header is in place before that one looks."""

    def __init__(self, get_response):
        self.get_response = get_response

    def process_view(self, request, view_func, view_args, view_kwargs):
        request.analytics = counting(request)

    def __call__(self, request):
        response = self.get_response(request)
        found = getattr(request, "analytics", None)
        if (
            found
            and "Content-Security-Policy" not in response
            and not hasattr(response, "_csp_config")
        ):
            response.headers["Content-Security-Policy"] = build_policy(widened(found.origin))
        return response
