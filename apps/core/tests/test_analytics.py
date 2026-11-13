"""The visit counter (analytics slice): off unless the founder's file names the host, on the fixed public pages only, once, with the page's own path and no query string, never for a signed-in visitor, and with one more address in the policy of a counted page and nowhere else. The pinned count.js matches its recorded hash."""

import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from django.conf import settings as django_settings
from django.urls import NoReverseMatch, reverse
from django.utils import translation
from django.utils.csp import build_policy

from apps.core import analytics
from apps.pages import public

ROOT = Path(__file__).resolve().parents[3]
VENDOR = ROOT / "apps" / "core" / "static" / "core" / "vendor" / "goatcounter"
ORIGIN = "https://bettervolunteer.goatcounter.com"
ENDPOINT = f"{ORIGIN}/count"
BASE_POLICY = build_policy(django_settings.SECURE_CSP)
COUNTED_POLICY = build_policy(analytics.widened(ORIGIN))


class Scripts(HTMLParser):
    """Every script tag of a page, as its attributes (an inline script would have no src)."""

    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.tags.append(dict(attrs))


def built():
    """The listed pages that exist and are open today."""
    names = []
    for name in sorted(analytics.COUNTED):
        try:
            reverse(name)
        except NoReverseMatch:
            continue
        short = name.removeprefix("pages:")
        if short in public.HIDDEN and not public.is_open(short):
            continue  # L6b: a page that waits for sign-off answers 404 until it is open
        names.append(name)
    return names


@pytest.fixture
def counting(monkeypatch):
    """The counter on for the test client's host."""
    on = analytics.Counter(endpoint=ENDPOINT, hosts=frozenset({"testserver"}))
    monkeypatch.setattr(analytics, "counter", lambda: on)
    return on


@pytest.fixture
def founders_file(tmp_path, monkeypatch):
    """Write a version of data/analytics.json and read it afresh; the real one comes back after."""

    def write(text):
        path = tmp_path / "analytics.json"
        path.write_text(text, encoding="utf-8")
        monkeypatch.setattr(analytics, "SOURCE", path)
        analytics.counter.cache_clear()

    yield write
    analytics.counter.cache_clear()


def test_the_file_is_a_draft_with_a_public_https_address_and_names_only_the_main_host():
    data = json.loads(analytics.SOURCE.read_text(encoding="utf-8"))
    assert list(data)[0] == "_status"
    assert data["_status"] == "DRAFT: founder to confirm"
    assert set(data) == {"_status", "_about", "enabled", "endpoint", "hosts"}
    assert urlsplit(data["endpoint"]).scheme == "https"
    assert urlsplit(data["endpoint"]).hostname.endswith(".goatcounter.com")
    assert data["hosts"] == [
        "bettervolunteer.org",
        "il.bettervolunteer.org",
    ]  # never testserver, localhost or 127.0.0.1


def test_the_real_file_counts_the_main_address_and_not_the_test_host(db, client, settings):
    settings.ALLOWED_HOSTS = ["testserver", "bettervolunteer.org"]
    main = client.get("/en/", HTTP_HOST="bettervolunteer.org")
    assert main.content.decode().count("data-goatcounter=") == 1
    assert main["Content-Security-Policy"] == COUNTED_POLICY
    local = client.get("/en/")
    assert "goatcounter" not in local.content.decode()
    assert local["Content-Security-Policy"] == BASE_POLICY


@pytest.mark.parametrize("lang", ["en", "he"])
@pytest.mark.parametrize("name", built())
def test_a_counted_page_has_the_counter_once_with_its_own_path(db, client, counting, name, lang):
    with translation.override(lang):
        path = reverse(name)
    response = client.get(path + "?q=a-private-search&utm_source=elsewhere")
    assert response.status_code == 200
    scripts = Scripts(response.content.decode()).tags
    assert all("src" in tag for tag in scripts)  # no inline script, ever
    sources = [tag["src"] for tag in scripts]
    counters = [tag for tag in scripts if "data-goatcounter" in tag]
    assert len(counters) == 1 and counters[0]["data-goatcounter"] == ENDPOINT
    assert "goatcounter/count.js" in counters[0]["src"]
    assert sum("core/counter.js" in src for src in sources) == 1
    assert (
        sources.index(counters[0]["src"])
        < [i for i, s in enumerate(sources) if "core/counter.js" in s][0]
    )
    options = json.loads(counters[0]["data-goatcounter-settings"])
    assert options == {"no_onload": True, "no_events": True, "path": path}
    assert "a-private-search" not in json.dumps(scripts) and "elsewhere" not in json.dumps(scripts)
    assert response["Content-Security-Policy"] == COUNTED_POLICY


def test_a_counted_page_policy_differs_in_connect_src_only():
    base, counted = django_settings.SECURE_CSP, analytics.widened(ORIGIN)
    assert [key for key in base if base[key] != counted[key]] == ["connect-src"]
    assert counted["connect-src"] == [*base["connect-src"], ORIGIN]
    directives = dict(part.split(" ", 1) for part in COUNTED_POLICY.split("; "))
    assert directives["script-src"] == "'self'"
    assert directives["connect-src"] == f"'self' {ORIGIN}"
    assert directives["img-src"] == "'self' data:"


@pytest.mark.parametrize("name", built())
def test_a_signed_in_member_is_not_counted(db, client, counting, volunteer, name):
    client.force_login(volunteer)
    response = client.get(reverse(name))
    assert "goatcounter" not in response.content.decode()
    assert response["Content-Security-Policy"] == BASE_POLICY


def test_only_a_plain_page_view_counts(db, client, counting):
    response = client.post(reverse("waitlist:join"), {})
    assert "goatcounter" not in response.content.decode()
    assert response["Content-Security-Policy"] == BASE_POLICY


def test_another_host_is_not_counted(db, client, monkeypatch):
    on = analytics.Counter(endpoint=ENDPOINT, hosts=frozenset({"bettervolunteer.org"}))
    monkeypatch.setattr(analytics, "counter", lambda: on)
    response = client.get("/en/")  # testserver
    assert "goatcounter" not in response.content.decode()
    assert response["Content-Security-Policy"] == BASE_POLICY


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not json",
        "[]",
        '{"enabled": false, "endpoint": "https://a.goatcounter.com/count", "hosts": ["testserver"]}',
        '{"enabled": "yes", "endpoint": "https://a.goatcounter.com/count", "hosts": ["testserver"]}',
        '{"enabled": true, "endpoint": "http://a.goatcounter.com/count", "hosts": ["testserver"]}',
        '{"enabled": true, "endpoint": "https://", "hosts": ["testserver"]}',
        '{"enabled": true, "endpoint": "https://a.goatcounter.com/count"}',
        '{"enabled": true, "endpoint": "https://a.goatcounter.com/count", "hosts": "testserver"}',
        '{"enabled": true, "endpoint": "https://a.goatcounter.com/count", "hosts": [1]}',
    ],
)
def test_a_file_that_is_off_or_cannot_be_used_means_no_counter_and_no_error(
    db, client, founders_file, text
):
    founders_file(text)
    assert analytics.counter() is None
    response = client.get("/en/")
    assert response.status_code == 200 and "goatcounter" not in response.content.decode()


def test_a_missing_file_means_no_counter(db, client, founders_file, tmp_path, monkeypatch):
    monkeypatch.setattr(analytics, "SOURCE", tmp_path / "missing.json")
    analytics.counter.cache_clear()
    assert analytics.counter() is None
    assert client.get("/en/").status_code == 200


def test_a_good_file_counts_the_host_it_names(db, client, founders_file):
    founders_file(json.dumps({"enabled": True, "endpoint": ENDPOINT, "hosts": ["TestServer"]}))
    response = client.get("/en/")
    assert response.content.decode().count("data-goatcounter=") == 1
    assert response["Content-Security-Policy"] == COUNTED_POLICY


def test_the_pinned_script_is_the_recorded_file_and_licensed():
    recorded = re.search(r"sha256: `([0-9a-f]{64})`", (VENDOR / "README.md").read_text("utf-8"))
    assert recorded, "the README records the file's sha256"
    script = (VENDOR / "count.js").read_bytes()
    assert hashlib.sha256(script).hexdigest() == recorded.group(1)
    assert b"ISC license" in script[:300]
    assert "Permission to use, copy, modify" in (VENDOR / "LICENSE.txt").read_text("utf-8")
