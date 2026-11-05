"""Rate limits for the waiting list through Django's cache API: shared by every instance, because the cache is the database table `bv_cache` (slice L2)."""

import hashlib
import time

from allauth.core.internal.ratelimit import get_ip
from django.conf import settings as django_settings
from django.core.cache import cache

from . import config


def _now():
    return time.time()


def _key(scope, who):
    """The cache key holds a salted hash, so neither an address nor an IP address sits in the cache in the clear."""
    digest = hashlib.sha256(f"{django_settings.SECRET_KEY}|{scope}|{who}".encode()).hexdigest()
    return f"waitlist:{scope}:{digest[:32]}"


def hit(scope, who, limit, window, weight=1):
    """Count `weight` tries by `who` in a fixed window; False once they pass `limit`.

    The count and its start are kept together with an explicit expiry, so every cache backend gives the
    same window (a bare `incr` would restart the expiry on the database cache). Two requests at the same
    instant can undercount by one; that is fine for a brake on abuse.
    """
    now = _now()
    key = _key(scope, who)
    count, start = cache.get(key, (0, now))
    if now - start >= window:
        count, start = 0, now
    count += weight
    cache.set(key, (count, start), timeout=max(1, int(start + window - now)))
    return count <= limit


def client_of(request):
    """The visitor's address exactly as allauth counts it for its own limits, so `ALLAUTH_TRUSTED_PROXY_COUNT` governs both.

    Behind Cloud Run `REMOTE_ADDR` is the proxy, so it is never read directly here; allauth takes the visitor from
    `X-Forwarded-For` (the entry the trusted proxies wrote, never one the visitor sent) and folds IPv6 to its /64.
    """
    return get_ip(request)


def client_ok(request, scope, weight=1):
    """One browser's tries at a form (join or remove)."""
    s = config.settings()
    return hit(f"{scope}-client", client_of(request), s.client_tries, s.client_window, weight)


def address_ok(scope, email):
    """One address's tries at a form; counts every try, so it says nothing about whether the address is on the list."""
    s = config.settings()
    return hit(f"{scope}-address", email, s.address_tries, s.address_window)


def trapped(request):
    """A filled honeypot: the sender is a script. Counts heavily against its browser; the caller still gives the usual answer."""
    client_ok(request, "join", weight=config.settings().honeypot_weight)
