"""Update-delivery check in headless Chrome at 375 px (stdlib only, reuses scripts/shot.py): a new release arrives, typed input is never lost, the page never reloads by itself."""
# Usage: uv run python scripts/update_flow_check.py [--serve] [--base http://127.0.0.1:8770] [--width 375] [--page /en/login/]
# A small proxy sits in front of the local server and can pretend to be a newer release: /version.json answers a new number,
# the page's data-release changes, and (for the worker cases) /sw.js and its cache name change, so Chrome finds a new worker.
# Cases (each in a fresh Chrome profile): 1 first visit installs the worker and shows no banner; 2 a new release shows the
# banner and the page does not reload; 3 typed text survives the banner and a declined confirm; 4 a clean page updates on
# tap, reloads once and the new worker takes over; 5 a new release seen only through /version.json still updates on tap;
# 6 a tap made while the new worker is still installing must still end with the new worker in control.
# Exit code 1 when any case fails. Local servers only, never production.

import argparse
import http.client
import json
import re
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import shot

NEW = "zznewrelease"
STATE = {"mode": "old", "upstream": ("127.0.0.1", 0)}  # mode: old | version | worker


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        host, port = STATE["upstream"]
        if STATE["mode"] == "slow" and "/offline/" in self.path:
            time.sleep(4)  # the new worker keeps installing, so a tap can come before it is waiting
        conn = http.client.HTTPConnection(host, port, timeout=30)
        headers = {
            k: v for k, v in self.headers.items() if k.lower() not in ("host", "accept-encoding")
        }
        conn.request("GET", self.path, headers=headers)
        reply = conn.getresponse()
        body = reply.read()
        path = urlsplit(self.path).path
        mode = STATE["mode"]
        ctype = reply.getheader("Content-Type", "")
        if mode != "old":
            if path == "/version.json":
                body = json.dumps({"release": NEW}).encode()
            elif "text/html" in ctype:
                body = re.sub(
                    rb'data-release="[^"]*"', b'data-release="' + NEW.encode() + b'"', body
                )
            elif path == "/sw.js" and mode in ("worker", "slow"):
                text = body.decode()
                text = re.sub(r'const RELEASE = "[^"]*";', f'const RELEASE = "{NEW}";', text)
                body = (text + f"\n// {NEW}\n").encode()
        self.send_response(reply.status)
        for key, value in reply.getheaders():
            if key.lower() not in (
                "content-length",
                "transfer-encoding",
                "connection",
                "content-encoding",
            ):
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_proxy(upstream_port):
    STATE["upstream"] = ("127.0.0.1", upstream_port)
    STATE["mode"] = "old"
    server = ThreadingHTTPServer(("127.0.0.1", shot.free_port()), Proxy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def until(cdp, expression, seconds=20):
    for _ in range(int(seconds * 10)):
        try:
            if cdp.value(expression, wait=True):
                return True
        except (RuntimeError, ConnectionError):
            pass  # the page is reloading
        time.sleep(0.1)
    return False


def open_page(cdp, url, width):
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        width=width,
        height=812,
        deviceScaleFactor=1,
        mobile=True,
    )
    cdp.call("Page.navigate", url=url)
    until(cdp, "document.readyState === 'complete'")
    # the worker is registered on load; wait until it controls the page after the first install
    until(cdp, "navigator.serviceWorker.getRegistration().then(r => !!(r && r.active))")


PAGE_JS = {
    "banner": "(() => { const b = document.getElementById('update-banner'); return !!b && !b.hidden && b.getBoundingClientRect().width > 0; })()",
    "fits": "(() => { const r = document.getElementById('update-banner').getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.height > 0 && document.documentElement.scrollWidth <= document.documentElement.clientWidth; })()",
    "tap": "document.querySelector('#update-banner button').click()",
    "return": "window.dispatchEvent(new Event('online'))",
    "marker": "window.__marker",
    "caches": "caches.keys()",
}


def run_case(number, width, base, page, mode):
    """Returns (passed, detail). A fresh Chrome profile for every case, so no worker state leaks between them."""
    chrome, profile, cdp = shot.start_chrome()
    try:
        STATE["mode"] = "old"
        open_page(cdp, base + page, width)
        cdp.value("window.__marker = 'alive'")
        if number == 1:
            hidden = not cdp.value(PAGE_JS["banner"])
            keys = cdp.value(PAGE_JS["caches"], wait=True) or []
            ok = (
                hidden
                and any(k.startswith("bv-release-") for k in keys)
                and cdp.value(PAGE_JS["marker"]) == "alive"
            )
            return ok, f"banner hidden={hidden}, caches={keys}"
        typed = "Typed text 123"
        field = "document.querySelector('input[type=email],input[type=text]:not([type=hidden]),textarea')"
        if number == 3:
            cdp.value(
                f"(() => {{ const f = {field}; f.focus(); f.value = {json.dumps(typed)}; f.dispatchEvent(new Event('input', {{bubbles: true}})); window.__asked = 0; window.confirm = () => {{ window.__asked++; return false; }}; }})()"
            )
        STATE["mode"] = mode
        cdp.value(PAGE_JS["return"])
        shown = until(cdp, PAGE_JS["banner"], 25)
        if not shown:
            return False, "banner never appeared"
        fits = cdp.value(PAGE_JS["fits"])
        if number == 2:
            time.sleep(2)
            ok = fits and cdp.value(PAGE_JS["marker"]) == "alive"
            return (
                ok,
                f"banner fits {width} px={fits}, page not reloaded={cdp.value(PAGE_JS['marker']) == 'alive'}",
            )
        if number == 3:
            cdp.value(PAGE_JS["tap"])
            time.sleep(2)
            value = cdp.value(f"{field}.value")
            asked = cdp.value("window.__asked")
            alive = cdp.value(PAGE_JS["marker"]) == "alive"
            return (
                value == typed and asked == 1 and alive,
                f"text kept={value == typed}, confirm asked={asked}, no reload={alive}",
            )
        # cases 4 to 6: a clean page, one tap (case 4 waits until the new worker is waiting, case 6 does not)
        if number == 4:
            until(cdp, "navigator.serviceWorker.getRegistration().then(r => !!(r && r.waiting))")
        cdp.value(PAGE_JS["tap"])
        reloaded = until(cdp, "window.__marker === undefined", 25)
        until(cdp, "document.readyState === 'complete'")
        again = cdp.value(PAGE_JS["banner"])
        if number in (4, 6):
            took = until(
                cdp,
                f"caches.keys().then(k => k.includes('bv-release-{NEW}') && !k.some(n => n.startsWith('bv-release-') && n !== 'bv-release-{NEW}'))",
                20,
            )
            return (
                reloaded and took and not again,
                f"reloaded={reloaded}, new worker cache only={took}, banner gone={not again}",
            )
        return reloaded and not again, f"reloaded={reloaded}, banner gone after reload={not again}"
    finally:
        chrome.terminate()
        shutil.rmtree(profile, ignore_errors=True)


CASES = [
    (1, "first visit installs the worker, no banner, no reload", "old"),
    (2, "new release shows the banner at this width, page does not reload", "worker"),
    (3, "typed text survives the banner and a declined confirm", "worker"),
    (4, "clean page: tap updates, one reload, new worker in control", "worker"),
    (5, "release seen only through /version.json: tap reloads to the new page", "version"),
    (6, "tap while the new worker is still installing: new worker ends in control", "slow"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true", help="start the dev server")
    parser.add_argument("--base", default="http://127.0.0.1:8770")
    parser.add_argument("--width", type=int, default=375)
    parser.add_argument("--page", default="/en/login/", help="a page with a text or email field")
    args = parser.parse_args()
    if "nomadic" in args.base or "bettervolunteer" in args.base:
        sys.exit("Refusing to run against a live site.")
    server = None
    if args.serve:
        port = shot.free_port()
        server, args.base = shot.start_server(port), f"http://127.0.0.1:{port}"
    proxy, front = start_proxy(urlsplit(args.base).port)
    passed = 0
    try:
        for number, label, mode in CASES:
            try:
                ok, detail = run_case(number, args.width, front, args.page, mode)
            except Exception as error:  # a crash is a failure, not a pass
                ok, detail = False, f"error: {error}"
            passed += ok
            print(f"{'PASS' if ok else 'FAIL'}  case {number}: {label} ({detail})")
    finally:
        proxy.shutdown()
        if server:
            server.terminate()
    print(f"{passed} of {len(CASES)} cases pass at {args.width} px")
    sys.exit(0 if passed == len(CASES) else 1)


if __name__ == "__main__":
    main()
