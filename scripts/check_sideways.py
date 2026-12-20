"""Guard (BV-P1): no page scrolls sideways at 375 px, public and signed in, nor the home page's header in any of the ten languages from 340 to 1024 px, in headless Chrome over the DevTools protocol."""
# Usage: uv run python scripts/check_sideways.py   (also run by scripts/check.py; skipped with a note when Chrome is not installed)
# A phone shows the page at its layout width: a page that is wider than 375 px shows its right side off the screen (the Settings button on 2026-12-12).
# The width is measured with clientWidth, never innerWidth: on a phone emulation innerWidth grows with the page and hides the overflow.
# Serves the sandbox site (made-up people at example.com, its own database file) on a free port; nothing real is read or written.

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import shot  # noqa: E402

WIDTH = 375
LANGS = ("en", "he")
# The menu offers ten languages (owner, 2026-12-17) and long labels push the header: the home page in each, at the widths that failed.
ALL_LANGS = (
    "en",
    "he",
    "ar",
    "ru",
    "es",
    "fr",
    "pt-br",
    "de",
    "zh-hans",
    "hi",
    "vi",
    "tl",
    "ko",
    "uk",
    "am",
)
HEADER_WIDTHS = (340, 375, 400, 768, 1024)
PUBLIC = [
    "/",
    "/nonprofits/",
    "/businesses/",
    "/find/",
    "/calendar/",
    "/levels/",
    "/privacy/",
    "/join/",
    "/login/",
]
SIGNED_IN = ["/", "/home/", "/settings/", "/hours/", "/find/", "/profile/"]
SIGNED_IN_AS = "seasoned"  # a sandbox person with history
MEASURE = (
    "JSON.stringify({over: document.documentElement.scrollWidth - document.documentElement.clientWidth,"
    " who: (() => { let m = 0, w = ''; document.querySelectorAll('body *').forEach(e => { const r = e.getBoundingClientRect();"
    " if (r.width && r.right > m) { m = r.right; w = e.tagName + '.' + (e.className || '').toString().split(' ')[0]; } }); return w + ' to ' + Math.round(m); })()})"
)
SIGNIN_JS = (
    "(() => { const i = [...document.querySelectorAll('input[name=person]')].find(x => x.value === %s);"
    " if (!i) return false; i.form.querySelector('button[type=submit]').click(); return true; })()"
)


def serve(port, settings):
    env = dict(os.environ, DJANGO_SETTINGS_MODULE=settings)
    run = {"cwd": ROOT, "env": env, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    steps = [
        ["scripts/i18n.py", "compile"],
        ["manage.py", "migrate", "--noinput"],
        ["manage.py", "createcachetable"],
    ]
    if settings.endswith("sandbox"):
        steps += [["manage.py", "flush", "--noinput"], ["manage.py", "seed_sandbox"]]
    for args in steps:
        subprocess.run([sys.executable, *args], check=True, **run)
    server = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", "--noreload", f"127.0.0.1:{port}"], **run
    )
    shot.wait_http(f"http://127.0.0.1:{port}/health")
    return server


def resize(cdp, width):
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        width=width,
        height=812,
        deviceScaleFactor=1,
        mobile=True,
    )


def measure(cdp, url):
    resize(cdp, WIDTH)
    cdp.call("Page.navigate", url="about:blank")
    cdp.call("Page.navigate", url=url)
    for _ in range(150):
        if cdp.value(f"location.href === {json.dumps(url)} && document.readyState === 'complete'"):
            break
        time.sleep(0.1)
    cdp.value(shot.EAGER_JS)  # a lazy image far down is never fetched, so waiting for it never ends
    cdp.value(shot.WAIT_JS, wait=True)
    return json.loads(cdp.value(MEASURE))


def pages(cdp, base, paths, label, errors):
    for lang in LANGS:
        for path in paths:
            m = measure(cdp, f"{base}/{lang}{path}")
            if m["over"] > 0:
                errors.append(
                    f"{label}/{lang}{path} is {WIDTH + m['over']} px wide at {WIDTH} px (widest: {m['who']})"
                )


def headers(cdp, base, errors):
    for lang in ALL_LANGS:
        measure(cdp, f"{base}/{lang}/")  # loaded once, then resized: CI pays for every page load
        for width in HEADER_WIDTHS:
            resize(cdp, width)
            m = json.loads(cdp.value(MEASURE))
            if m["over"] > 0:
                errors.append(
                    f"/{lang}/ is {width + m['over']} px wide at {width} px (widest: {m['who']})"
                )


def check_sideways(files=None, read=None):
    if not shot.CHROME:
        print("sideways      skipped: Chrome is not installed (set BV_CHROME)")
        return []
    errors, chrome = [], None
    # Public pages as a visitor sees them under the dev settings (sign-up by invitation, as in production),
    # then under the sandbox, where sign-up is open and the made-up people can sign in.
    for settings, signed_in in (("config.settings.dev", False), ("config.settings.sandbox", True)):
        port = shot.free_port()
        server = serve(port, settings)
        chrome, _profile, cdp = shot.start_chrome()
        base = f"http://127.0.0.1:{port}"
        try:
            pages(cdp, base, PUBLIC, "", errors)
            if not signed_in:
                headers(cdp, base, errors)
            else:
                measure(cdp, base + "/sandbox/")
                cdp.value(SIGNIN_JS % json.dumps(SIGNED_IN_AS))
                time.sleep(2.5)
                pages(cdp, base, SIGNED_IN, "signed in ", errors)
        finally:
            chrome.terminate()
            server.terminate()
    return errors


if __name__ == "__main__":
    found = check_sideways()
    print("\n".join(found) or f"no page scrolls sideways at {WIDTH} px")
    sys.exit(1 if found else 0)
