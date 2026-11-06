"""Smoke test for a running site: health check, home pages, translations, static files and security headers. A run.app address is tested through its redirect to the main address."""
# Usage: python3 scripts/smoke.py BASE_URL [--forwarded-https]
#   --forwarded-https  send X-Forwarded-Proto: https, as Cloud Run does; use it against http://localhost.
# Used by CI against the built image and by the deploy workflow against the run.app URL. That address answers every page except
# /health with a 301 to the main address (slice L4), so the pages are tested where the redirect leads and the redirect is one more check.

import re
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(base, path, forwarded):
    """Return (status, headers, body) without following redirects."""
    request = urllib.request.Request(base.rstrip("/") + path)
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


def follow_run_app_redirect(base, forwarded, check):
    """A run.app address sends every page except /health to the main address: prove it, then give back the address to test the pages on (the main one when the redirect is right, else the one given). Any other address is tested as it is."""
    if not (urlsplit(base).hostname or "").endswith(".run.app"):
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
    )
    check(
        "run.app redirects to the main address",
        ok,
        "status %s, to %s" % (status, location or "nowhere"),
    )
    return "https://%s" % target.hostname if ok else base


def run_checks(base, forwarded):
    results = []

    def check(name, ok, measured):
        results.append((name, bool(ok), measured))

    status, _, body = fetch(base, "/health", forwarded)
    check(
        "health returns ok",
        status == 200 and body.strip() == "ok",
        "status %s, body %r" % (status, body[:20]),
    )

    base = follow_run_app_redirect(base, forwarded, check)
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
    return results


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    forwarded = "--forwarded-https" in argv
    if len(args) != 1:
        print(__doc__.splitlines()[0] + "\nusage: smoke.py BASE_URL [--forwarded-https]")
        return 2
    base = args[0]
    if not wait_until_ready(base, forwarded, 90):
        print("FAIL  %s did not answer /health within 90 seconds" % base)
        return 1
    results = run_checks(base, forwarded)
    for name, ok, measured in results:
        print("%-5s %-36s %s" % ("ok" if ok else "FAIL", name, measured))
    failed = [name for name, ok, _ in results if not ok]
    print(
        "all %d checks passed" % len(results) if not failed else "%d check(s) failed" % len(failed)
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
