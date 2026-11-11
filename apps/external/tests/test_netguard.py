"""The fetch guard: https only, public addresses only (re-checked at each redirect), size, time, redirect limits, a fixed user agent and no cookies."""

import socket

import pytest

from apps.external import netguard
from apps.external.netguard import FetchError


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/a.ics",
        "ftp://example.com/a.ics",
        "file:///etc/passwd",
        "https://user:pw@example.com/a.ics",
        "https://example.com:8443/a.ics",
        "https://127.0.0.1/a.ics",
        "https://[::1]/a.ics",
        "https://169.254.169.254/latest/meta-data/",
        "https://localhost/a.ics",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://printer.local/a.ics",
        "https://example.com/a b.ics",
        "https://example.com/" + "a" * 600,
        "",
    ],
)
def test_check_url_refuses(url):
    with pytest.raises(FetchError):
        netguard.check_url(url)


def test_check_url_accepts_a_plain_https_address():
    assert netguard.check_url("https://Example.com./cal/a.ics?x=1#top") == (
        "example.com",
        "/cal/a.ics?x=1",
    )


@pytest.mark.parametrize(
    "ip, public",
    [
        ("8.8.8.8", True),
        ("93.184.216.34", True),
        ("10.0.0.1", False),
        ("172.16.5.5", False),
        ("192.168.1.1", False),
        ("127.0.0.1", False),
        ("169.254.169.254", False),
        ("100.64.0.1", False),
        ("0.0.0.0", False),  # noqa: S104  (the unspecified address must be refused)
        ("224.0.0.1", False),
        ("::1", False),
        ("fe80::1", False),
        ("fc00::1", False),
        ("::ffff:127.0.0.1", False),
        ("::ffff:10.1.2.3", False),
        ("2606:4700:4700::1111", True),
    ],
)
def test_is_public(ip, public):
    assert netguard.is_public(ip) is public


def _answers(monkeypatch, *addresses):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in addresses
        ],
    )


def test_a_name_that_resolves_inside_is_refused(monkeypatch):
    _answers(monkeypatch, "10.0.0.5")
    with pytest.raises(FetchError) as caught:
        netguard.resolve("calendar.example.org")
    assert caught.value.code == "blocked"


def test_a_name_with_one_inside_answer_among_public_ones_is_refused(monkeypatch):
    _answers(monkeypatch, "93.184.216.34", "169.254.169.254")
    with pytest.raises(FetchError):
        netguard.resolve("calendar.example.org")


def test_a_public_name_gives_its_address(monkeypatch):
    _answers(monkeypatch, "93.184.216.34")
    assert netguard.resolve("calendar.example.org") == "93.184.216.34"


def _script(monkeypatch, steps):
    """Replace the network: each call of `request` answers the next step; every name resolves by `names`."""
    calls = []

    def fake(host, ip, path, deadline, max_bytes):
        calls.append((host, ip, path))
        return steps[len(calls) - 1]

    monkeypatch.setattr(netguard, "request", fake)
    return calls


def test_a_redirect_to_an_inside_address_is_refused(monkeypatch):
    names = {"a.example.org": "93.184.216.34", "b.example.org": "10.0.0.9"}

    def fake_getaddrinfo(host, *a, **k):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (names[host], 443))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    calls = _script(monkeypatch, [(302, "https://b.example.org/x.ics", b"")])
    with pytest.raises(FetchError) as caught:
        netguard.fetch("https://a.example.org/c.ics")
    assert caught.value.code == "blocked"
    assert len(calls) == 1  # the second hop was never requested


def test_a_redirect_to_http_or_a_literal_address_is_refused(monkeypatch):
    _answers(monkeypatch, "93.184.216.34")
    for target in ("http://a.example.org/x.ics", "https://127.0.0.1/x.ics"):
        _script(monkeypatch, [(301, target, b"")])
        with pytest.raises(FetchError):
            netguard.fetch("https://a.example.org/c.ics")


def test_redirects_are_limited(monkeypatch):
    _answers(monkeypatch, "93.184.216.34")
    _script(monkeypatch, [(302, "https://a.example.org/next", b"")] * 10)
    with pytest.raises(FetchError) as caught:
        netguard.fetch("https://a.example.org/c.ics")
    assert caught.value.code == "redirects"


def test_a_relative_redirect_followed_then_the_body_returned(monkeypatch):
    _answers(monkeypatch, "93.184.216.34")
    calls = _script(monkeypatch, [(302, "/other.ics", b""), (200, "", b"BEGIN:VCALENDAR")])
    assert netguard.fetch("https://a.example.org/c.ics") == b"BEGIN:VCALENDAR"
    assert calls[1][2] == "/other.ics"
    assert calls[1][1] == "93.184.216.34"  # the connection is made to the address that was checked


@pytest.mark.parametrize("status, code", [(404, "not_found"), (500, "refused"), (403, "refused")])
def test_other_statuses_fail(monkeypatch, status, code):
    _answers(monkeypatch, "93.184.216.34")
    _script(monkeypatch, [(status, "", b"")])
    with pytest.raises(FetchError) as caught:
        netguard.fetch("https://a.example.org/c.ics")
    assert caught.value.code == code


class FakeResponse:
    status = 200

    def __init__(self, chunks):
        self.chunks = list(chunks)

    def getheader(self, name):
        return None

    def read(self, n):
        return self.chunks.pop(0) if self.chunks else b""


class FakeConnection:
    seen = {}

    def __init__(self, host, ip, timeout):
        FakeConnection.seen = {"host": host, "ip": ip}
        self.response = FakeResponse([b"x" * 600, b"y" * 600])

    def request(self, method, path, headers):
        FakeConnection.seen |= {"method": method, "path": path, "headers": headers}

    def getresponse(self):
        return self.response

    def close(self):
        pass


def test_the_request_sends_a_fixed_agent_and_nothing_personal(monkeypatch):
    monkeypatch.setattr(netguard, "_Pinned", FakeConnection)
    import time

    status, _loc, body = netguard.request(
        "a.example.org", "93.184.216.34", "/c.ics", time.monotonic() + 5, 5000
    )
    sent = {k.lower() for k in FakeConnection.seen["headers"]}
    assert status == 200 and len(body) == 1200
    assert FakeConnection.seen["headers"]["User-Agent"] == netguard.USER_AGENT
    assert sent.isdisjoint({"cookie", "authorization", "referer", "x-forwarded-for"})
    assert FakeConnection.seen["headers"]["Accept-Encoding"] == "identity"


def test_a_body_over_the_cap_is_refused(monkeypatch):
    monkeypatch.setattr(netguard, "_Pinned", FakeConnection)
    import time

    with pytest.raises(FetchError) as caught:
        netguard.request("a.example.org", "93.184.216.34", "/c.ics", time.monotonic() + 5, 1000)
    assert caught.value.code == "too_big"


def test_a_spent_deadline_is_a_timeout(monkeypatch):
    monkeypatch.setattr(netguard, "_Pinned", FakeConnection)
    import time

    with pytest.raises(FetchError) as caught:
        netguard.request("a.example.org", "93.184.216.34", "/c.ics", time.monotonic() - 1, 1000)
    assert caught.value.code == "timeout"
