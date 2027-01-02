"""Smoke test for a running site: health check, home pages, one page that reads the database, translations, static files and security headers. A run.app address is tested through its redirect to the main address; the address of a tagged revision (`<tag>---<service>.run.app`, used by the deploy before traffic moves) is tested as it is."""
# Usage: python3 scripts/smoke.py BASE_URL [--forwarded-https] [--host HOST] [--country US|IL]
#   --forwarded-https  send X-Forwarded-Proto: https, as Cloud Run does; use it against http://localhost.
#   --host HOST        the instance's own host (slice CS2, for example il.bettervolunteer.org): a run.app address must redirect there and the home page's canonical link must name it.
#   --country CC       the country this instance serves (BV_COUNTRY): it refuses the other country's form (404) and opens its own. Without these two options there are 9 checks (10 on a run.app address): the 8 of before and the database page below.
# Used by CI against the built image and by the deploy workflow against the run.app URL. That address answers every page except
# /health with a 301 to the main address (slice L4), so the pages are tested where the redirect leads and the redirect is one more check.

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

AGENT = "BetterVolunteer-Smoke/1.0"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(base, path, forwarded):
    """Return (status, headers, body) without following redirects."""
    # Our own name: urllib's default reads as a declared bot, whose shared daily allowance crawlers can use up (apps/core/heavy.py).
    request = urllib.request.Request(base.rstrip("/") + path, headers={"User-Agent": AGENT})
    if forwarded:
        request.add_header("X-Forwarded-Proto", "https")
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=30) as response:
            return response.status, response.headers, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read().decode("utf-8", "replace")


def wait_until_ready(base, forwarded, seconds):
    """Cold starts take a few seconds: retry the health check until it answers."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            if fetch(base, "/health", forwarded)[0] == 200:
                return True
        except OSError:
            pass
        if time.monotonic() > deadline:
            return False
        time.sleep(2)


def is_tagged(hostname):
    """Cloud Run names a tagged revision `<tag>---<service address>`; apps/core/middleware.py (RunAppRedirect) lets that address answer."""
    return "---" in hostname.partition(".")[0]


def follow_run_app_redirect(base, forwarded, check, host=None):
    """A run.app address sends every page except /health to the main address: prove it, then give back the address to test the pages on (the main one when the redirect is right, else the one given). Any other address is tested as it is."""
    hostname = urlsplit(base).hostname or ""
    if not hostname.endswith(".run.app"):
        return base
    if is_tagged(hostname):
        # SR3: a tagged revision answers its own pages. A redirect here would send the test to the revision that serves now and prove nothing about the new one.
        status, _, _ = fetch(base, "/en/", forwarded)
        check("tagged revision answers its own pages", status == 200, "status %s" % status)
        return base
    status, headers, _ = fetch(base, "/en/", forwarded)
    location = headers.get("Location", "")
    target = urlsplit(location)
    ok = (
        status == 301
        and target.scheme == "https"
        and target.path == "/en/"
        and bool(target.hostname)
        and not target.hostname.endswith(".run.app")
        and (host is None or target.hostname == host)
    )
    check(
        "run.app redirects to the main address",
        ok,
        "status %s, to %s" % (status, location or "nowhere"),
    )
    return "https://%s" % target.hostname if ok else base


def check_instance(base, forwarded, check, host, country):
    """An instance's identity (slice CS2): the home page's canonical link names its own host, and BV_COUNTRY is the expected country (`?country=<other>` is a 404, its own country opens), so a deploy that serves the wrong database or the wrong settings is caught."""
    if host:
        _, _, home = fetch(base, "/en/", forwarded)
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', home)
        check(
            "canonical link names the host",
            bool(canonical) and canonical.group(1).startswith("https://%s/" % host),
            canonical.group(1) if canonical else "no canonical link",
        )
    if country:
        other = "IL" if country == "US" else "US"
        refused, _, _ = fetch(base, "/en/?country=%s" % other, forwarded)
        opened, _, _ = fetch(base, "/en/?country=%s" % country, forwarded)
        check(
            "serves only %s" % country,
            refused == 404 and opened == 200,
            "?country=%s: %s, ?country=%s: %s" % (other, refused, country, opened),
        )


def run_checks(base, forwarded, host=None, country=None):
    results = []

    def check(name, ok, measured):
        results.append((name, bool(ok), measured))

    status, _, body = fetch(base, "/health", forwarded)
    check(
        "health returns ok",
        status == 200 and body.strip() == "ok",
        "status %s, body %r" % (status, body[:20]),
    )

    base = follow_run_app_redirect(base, forwarded, check, host)
    status, headers, home = fetch(base, "/en/", forwarded)
    check(
        "English home page",
        status == 200 and "Better Volunteer" in home,
        "status %s, %d bytes" % (status, len(home)),
    )
    csp = headers.get("Content-Security-Policy", "")
    check(
        "CSP header",
        "default-src 'self'" in csp and "frame-ancestors 'none'" in csp,
        csp[:60] or "missing",
    )
    check(
        "Permissions-Policy header",
        "geolocation=(self)" in headers.get("Permissions-Policy", ""),
        headers.get("Permissions-Policy", "missing"),
    )
    check(
        "X-Frame-Options DENY",
        headers.get("X-Frame-Options") == "DENY",
        headers.get("X-Frame-Options", "missing"),
    )
    hsts = headers.get("Strict-Transport-Security", "")
    check("HSTS header", "max-age=31536000" in hsts, hsts or "missing")

    status, _, hebrew = fetch(base, "/he/", forwarded)
    check(
        "Hebrew home page, right to left",
        status == 200 and 'dir="rtl"' in hebrew and "עדיף להתנדב" in hebrew,
        "status %s" % status,
    )

    # /health never touches the database, so a database that refuses connections (a Neon quota, 2026-11-26) passed every check above while /en/find/ answered 500.
    status, _, _ = fetch(base, "/en/find/", forwarded)
    check("database-backed page (Find)", status == 200, "status %s" % status)

    match = re.search(r'href="(/static/[^"]+\.css)"', home)
    if match:
        status, headers, _ = fetch(base, match.group(1), forwarded)
        hashed = re.search(r"\.[0-9a-f]{12}\.css$", match.group(1)) is not None
        check(
            "hashed stylesheet served",
            status == 200 and hashed and "css" in headers.get("Content-Type", ""),
            "%s status %s" % (match.group(1), status),
        )
    else:
        check("hashed stylesheet served", False, "no stylesheet link on the home page")
    check_instance(base, forwarded, check, host, country)
    return results


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base")
    parser.add_argument("--forwarded-https", action="store_true")
    parser.add_argument("--host", help="the instance's own host name")
    parser.add_argument("--country", choices=("US", "IL"), help="the country this instance serves")
    try:
        options = parser.parse_args(argv[1:])
    except SystemExit as exit_request:
        return exit_request.code
    base, forwarded = options.base, options.forwarded_https
    if not wait_until_ready(base, forwarded, 90):
        print("FAIL  %s did not answer /health within 90 seconds" % base)
        return 1
    results = run_checks(base, forwarded, options.host, options.country)
    for name, ok, measured in results:
        print("%-5s %-36s %s" % ("ok" if ok else "FAIL", name, measured))
    failed = [name for name, ok, _ in results if not ok]
    print(
        "all %d checks passed" % len(results) if not failed else "%d check(s) failed" % len(failed)
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
