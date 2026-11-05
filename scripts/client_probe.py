"""Probe for the client-address setting on a live site: sends invalid waiting-list forms (nothing is stored) with a different X-Forwarded-For each time and reports when the site starts refusing; prints status counts only."""
# Usage: python3 scripts/client_probe.py BASE_URL [--tries N] [--family 4|6]
#   Run it only AFTER the change that sets ALLAUTH_TRUSTED_PROXY_COUNT is deployed. While the site still counts the proxy,
#   25 tries fill the one counter for the whole site and close the waiting list for everyone for 10 minutes.
# NOT a valid check on its own (docs/OPS.md, "Client address"): on 2026-11-05 its `--family 6` step reached the site from the same IPv4
#   address, so it tested no second visitor. Do not run it against production without the owner's yes.
# Reading the result (docs/OPS.md, "Client address behind Cloud Run"):
#   --tries 25 --family 4   a first refusal (429) at try 21 means the header you write is ignored; none means the number is too high.
#   --tries 1 --family 6    while the first machine is refused, one try from the other address family (or run it from a phone) must
#                           answer 200; a 429 means the whole site shares one counter.

import argparse
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

PATH = "/en/waitlist/"


def only_family(family):
    real = socket.getaddrinfo
    socket.getaddrinfo = lambda host, port, _fam=0, *rest, **kw: real(
        host, port, family, *rest, **kw
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--tries", type=int, default=1)
    parser.add_argument("--family", type=int, choices=(4, 6))
    args = parser.parse_args()
    if not 1 <= args.tries <= 25:
        raise SystemExit("--tries must be between 1 and 25")
    if args.family:
        only_family(socket.AF_INET if args.family == 4 else socket.AF_INET6)
    url = args.base.rstrip("/") + PATH
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    try:
        page = opener.open(url, timeout=30).read().decode()
    except (urllib.error.URLError, OSError) as error:
        raise SystemExit(f"cannot reach the site over this route: {error}") from None
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page)
    if not token:
        raise SystemExit("no form on the page")
    answers = []
    for number in range(1, args.tries + 1):
        body = urllib.parse.urlencode(
            {"csrfmiddlewaretoken": token.group(1), "email": "not-an-address"}
        ).encode()
        request = urllib.request.Request(
            url, body, {"Referer": url, "X-Forwarded-For": f"198.51.100.{number}"}
        )
        try:
            status = opener.open(request, timeout=30).status
        except urllib.error.HTTPError as error:
            status = error.code
        answers.append(status)
        if status == 429:
            break
    summary = {code: answers.count(code) for code in sorted(set(answers))}
    first = answers.index(429) + 1 if 429 in answers else None
    print(f"tries sent: {len(answers)}; answers: {summary}; first refusal at try: {first}")


if __name__ == "__main__":
    main()
