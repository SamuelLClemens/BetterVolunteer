"""TEMPORARY diagnostic, deleted once docs/OPS.md "Client address" is settled: logs how X-Forwarded-For arrives behind Cloud Run, as counts and kinds only, never an address."""

import contextlib
import hashlib
import ipaddress
import logging
import os
import threading
import time
from collections import Counter

logger = logging.getLogger("bv.xffdiag")
SALT = os.urandom(8)  # per process, never logged: a value is kept only as an 8-byte hash, in memory
CAP = 20_000  # distinct values kept per position; a d-number at the cap means "at least this many"
EVERY = (
    25  # once a host has sent FULL requests: one line per this many (a new shape is always logged)
)
FULL = 500  # every request of a host is logged, with its running d-numbers, until the host has sent this many: instances live minutes and serve a few pages
MAX_SHAPES = 60  # a visitor writing odd headers cannot make this log grow without bound
POSITIONS = (1, 2, 3)  # counted from the END of the header, the way allauth counts


def kind_of(value):
    """What sort of address a header entry is, never the address itself."""
    try:
        ip = ipaddress.ip_address(value.strip())
    except ValueError:
        return "bad"
    if ip.is_link_local:
        return "ll"
    if ip.is_loopback:
        return "lo"
    if ip.is_private:
        return "priv"
    return f"pub{ip.version}" if ip.is_global else "other"


def host_of(request):
    """Which front door the request came through: the main name, www, the run.app address or something else."""
    host = request.META.get("HTTP_HOST", "").lower().rsplit(":", 1)[0]
    if host.endswith(".run.app"):
        return "runapp"
    if host == "bettervolunteer.org":
        return "main"
    return "www" if host.startswith("www.") else "other"


class XffDiagnostic:
    """Put first in MIDDLEWARE (config/settings/prod.py). It never changes a request or a response and never raises."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.lock = threading.Lock()
        self.started = time.monotonic()
        self.seen = Counter()  # requests per host
        self.shapes = set()
        self.distinct = {}  # host -> place -> hashes: each front door is counted on its own

    def __call__(self, request):
        with contextlib.suppress(Exception):  # a diagnostic must never fail a request
            self.note(request)
        return self.get_response(request)

    def note(self, request):
        if request.path_info.startswith("/static/") or request.path_info == "/health":
            return
        header = request.META.get("HTTP_X_FORWARDED_FOR", "")
        entries = [part.strip() for part in header.split(",")] if header.strip() else []
        remote = request.META.get("REMOTE_ADDR", "")
        kinds = "+".join(kind_of(value) for value in reversed(entries[-4:])) or "none"
        host = host_of(request)
        shape = (
            f"host={host} n={min(len(entries), 9)} rem={kind_of(remote)} "
            f"eq={int(bool(entries) and entries[-1] == remote)} k={kinds}"
        )
        with self.lock:
            self.seen[host] += 1
            sets = self.distinct.setdefault(host, {place: set() for place in POSITIONS})
            for place in POSITIONS:
                if len(entries) >= place and len(sets[place]) < CAP:
                    digest = hashlib.blake2b(SALT + entries[-place].encode(), digest_size=8)
                    sets[place].add(digest.digest())
            new = shape not in self.shapes and len(self.shapes) < MAX_SHAPES
            if new:
                self.shapes.add(shape)
            seen = self.seen[host]
            if not new and seen > FULL and seen % EVERY:
                return
            counts = " ".join(f"d{place}={len(sets[place])}" for place in POSITIONS)
            up = int(time.monotonic() - self.started)
            why = "shape" if new else "every"
            logger.info("xffdiag %s %s seen=%d up=%d why=%s", shape, counts, seen, up, why)
