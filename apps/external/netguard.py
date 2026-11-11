"""Fetch a calendar address safely (slice R1b): https only, public addresses only (checked again at every redirect and pinned for the connection), size and time limits, no cookies, no credentials, one fixed user agent. Untrusted input: callers get the body bytes or a FetchError with a short code."""

import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit

from . import config

USER_AGENT = "BetterVolunteerCalendarBot/1.0 (+https://bettervolunteer.org/)"
MAX_URL = 500


class FetchError(Exception):
    """A fetch that did not give a calendar; `code` is short and safe to store and show."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def check_url(url):
    """(host, path) of an https address, or FetchError. Refuses other schemes, user names, odd ports, address literals and very long addresses."""
    if not isinstance(url, str) or len(url) > MAX_URL or any(c in url for c in "\r\n\t\x00 "):
        raise FetchError("bad_url")
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise FetchError("bad_url")
    try:
        port = parts.port
    except ValueError:
        raise FetchError("bad_url") from None
    if port not in (None, 443):
        raise FetchError("bad_url")
    host = parts.hostname.rstrip(".").lower()
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise FetchError("bad_url")  # an address literal skips the name check: not accepted
    if "." not in host or host.endswith((".local", ".internal", ".localhost")):
        raise FetchError("blocked")
    path = parts.path or "/"
    return host, path + (f"?{parts.query}" if parts.query else "")


def is_public(ip):
    """True only for a globally routable address: not private, loopback, link-local (the cloud metadata address), shared, multicast, reserved or unspecified."""
    address = ipaddress.ip_address(ip)
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_global and not address.is_multicast


def resolve(host):
    """The address to connect to: every address the name resolves to must be public, so a name that also points inside is refused."""
    try:
        found = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise FetchError("unreachable") from None
    addresses = [item[4][0] for item in found]
    if not addresses or not all(is_public(a) for a in addresses):
        raise FetchError("blocked")
    return addresses[0]


class _Pinned(http.client.HTTPSConnection):
    """Connects to the address already checked (so a second DNS answer cannot move it) and verifies the certificate for the real name."""

    def __init__(self, host, ip, timeout):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        sock = socket.create_connection((self._ip, 443), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def request(
    host, ip, path, deadline, max_bytes, accept="text/calendar, text/plain;q=0.5", agent=USER_AGENT
):
    """One GET: (status, location, body). No cookies are kept or sent, the body is capped, the whole read has a deadline."""
    left = deadline - time.monotonic()
    if left <= 0:
        raise FetchError("timeout")
    connection = _Pinned(host, ip, left)
    try:
        connection.request(
            "GET",
            path,
            headers={
                "User-Agent": agent,
                "Accept": accept,
                "Accept-Encoding": "identity",  # no compressed bodies: nothing to inflate
                "Connection": "close",
            },
        )
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308):
            return response.status, response.getheader("Location") or "", b""
        if response.status != 200:
            return response.status, "", b""
        body = bytearray()
        while chunk := response.read(65536):
            body += chunk
            if len(body) > max_bytes:
                raise FetchError("too_big")
            if time.monotonic() > deadline:
                raise FetchError("timeout")
        return 200, "", bytes(body)
    except FetchError:
        raise
    except (OSError, http.client.HTTPException, ssl.SSLError):
        raise FetchError("unreachable") from None
    finally:
        connection.close()


def fetch(url):
    """The calendar's bytes. Follows a few redirects, each checked like the first address."""
    s = config.settings()
    deadline = time.monotonic() + s.timeout_seconds
    for _hop in range(s.max_redirects + 1):
        host, path = check_url(url)
        status, location, body = request(host, resolve(host), path, deadline, s.max_bytes)
        if status == 200:
            return body
        if location and status in (301, 302, 303, 307, 308):
            url = urljoin(f"https://{host}{path}", location)
            continue
        raise FetchError("not_found" if status in (404, 410) else "refused")
    raise FetchError("redirects")


def get(url, *, accept, agent, max_bytes, timeout, redirects=3):
    """Another caller's fetch (R3 rich pages: a nonprofit's homepage and pictures) through the same guard: (final address, status, body). A 404 is returned, not raised, so the caller can read it as 'no such file'."""
    deadline = time.monotonic() + timeout
    for _hop in range(redirects + 1):
        host, path = check_url(url)
        status, location, body = request(
            host, resolve(host), path, deadline, max_bytes, accept, agent
        )
        if location and status in (301, 302, 303, 307, 308):
            url = urljoin(f"https://{host}{path}", location)
            continue
        return f"https://{host}{path}", status, body
    raise FetchError("redirects")
