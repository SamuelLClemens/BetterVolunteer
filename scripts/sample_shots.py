"""Sample screens for the business page (slice L6a): builds a throwaway database of made-up businesses and members, takes Perks, Scan and the member card at phone width in headless Chrome, stamps SAMPLE into each picture and saves WebP files for apps/pages/static/pages/img/."""
# Usage: uv run python scripts/sample_shots.py [--out apps/pages/static/pages/img]
# Nothing real is used: every person is a synthetic address at example.com, every business is named Sample, and the database is deleted at the end.

import argparse
import base64
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import shot  # noqa: E402  (the screenshot driver: Chrome over DevTools, the temporary server)

WIDTH, HEIGHT = 375, 812
STAMP = (
    "(() => { const bar = document.createElement('div');"
    " bar.textContent = 'SAMPLE \\u00b7 made-up names and numbers';"
    " const set = {position: 'fixed', left: '0', right: '0', bottom: '0', zIndex: '2147483647',"
    " padding: '6px 8px', background: '#111', color: '#fff', font: '700 12px sans-serif',"
    " letterSpacing: '0.04em', textAlign: 'center'};"
    " Object.assign(bar.style, set); document.body.appendChild(bar); return 1; })()"
)
BUSINESS = {
    "kind": "business",
    "summary": "A made-up business for sample screens",
    "description": "A made-up business for sample screens.",
    "country": "US",
    "city": "Austin",
    "website": "",
}
SHOPS = (
    ("Sample Bakery", "food", "1 Example Street, Austin", "30.2672", "-97.7431"),
    ("Sample Books", "culture", "2 Example Street, Austin", "30.2701", "-97.7402"),
    ("Sample Repairs", "services", "3 Example Street, Austin", "30.2644", "-97.7459"),
)


def seed():
    """Made-up people and businesses through the real rules (register, review, pledge, hours, scan). Returns the session ids and the address of the Scan page."""
    import django
    from django.test import Client

    django.setup()
    from decimal import Decimal

    from apps.accounts.models import User
    from apps.levels import services as levels
    from apps.levels.tests.conftest import give_hours
    from apps.orgs import services as orgs
    from apps.rewards import pledges, scan

    def person(name):
        return User.objects.create_user(f"{name}@example.com", display_name=name.title())

    school = orgs.register(
        person("sample-owner-school"),
        {**BUSINESS, "kind": "nonprofit", "name": "Sample Shelter"},
    )
    orgs.review(school, "approved", None)
    mine = None
    for name, category, address, lat, lng in SHOPS:
        owner = person("sample-owner-" + category)
        business = orgs.register(owner, {**BUSINESS, "name": name})
        orgs.review(business, "approved", None)
        pledges.take(
            owner,
            business,
            category=category,
            address=address,
            latitude=Decimal(lat),
            longitude=Decimal(lng),
        )
        mine = mine or (owner, business)
    owner, business = mine
    members = []
    for name in ("Sample Member", "Sample Friend", "Sample Neighbour"):
        member = User.objects.create_user(
            name.lower().replace(" ", "-") + "@example.com", display_name=name
        )
        give_hours(member, school, 72)
        members.append(member)
    for friend in members[1:]:  # two discounts already recorded, so the Scan page has a list
        scan.record(owner, business, levels.make_token(levels.card_for(friend)))
    code = levels.make_token(levels.card_for(members[0]))
    sessions = {}
    for key, user in (("owner", owner), ("member", members[0])):
        client = Client()
        client.force_login(user)
        sessions[key] = client.cookies["sessionid"].value
    return sessions, f"/en/o/{business.slug}/manage/scan/?code={code}"


def take(cdp, base, path, cookie, out, target=None):
    """One phone-width screen in the light theme, scrolled to `target` (a selector) when given, stamped, as a WebP file."""
    cdp.call("Network.clearBrowserCookies")
    cdp.call(
        "Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}]
    )
    if cookie:
        cdp.call("Network.setCookie", name="sessionid", value=cookie, url=base + "/")
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        width=WIDTH,
        height=HEIGHT,
        deviceScaleFactor=2,
        mobile=True,
    )
    cdp.call("Page.navigate", url="about:blank")
    url = base + path
    cdp.call("Page.navigate", url=url)
    for _ in range(150):
        if cdp.value("document.readyState === 'complete'") and cdp.value(
            "location.href !== 'about:blank'"
        ):
            break
        time.sleep(0.1)
    cdp.value(shot.WAIT_JS, wait=True)
    time.sleep(1.5)  # the list and the map finish drawing
    if target:
        cdp.value(
            f"window.scrollTo({{top: document.querySelector({target!r}).getBoundingClientRect().top + scrollY - 60, behavior: 'instant'}})"
        )
        time.sleep(1.5)  # scroll-triggered reveals finish
    cdp.value(STAMP)
    cdp.value("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))", wait=True)
    top = cdp.value("window.scrollY")  # a clip is in page coordinates: ask for where the window is
    clip = {"x": 0, "y": top, "width": WIDTH, "height": HEIGHT, "scale": 1}
    data = cdp.call("Page.captureScreenshot", format="webp", quality=82, clip=clip)["data"]
    out.write_bytes(base64.b64decode(data))
    print(f"{out}  ({out.stat().st_size // 1024} KB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "apps/pages/static/pages/img"))
    out = Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="bv-sample-"))
    os.environ["DATABASE_URL"] = f"sqlite:///{work / 'sample.sqlite3'}"
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.dev"
    port = shot.free_port()
    server = shot.start_server(port)
    base = f"http://127.0.0.1:{port}"
    chrome = profile = None
    try:
        sessions, scan_path = seed()
        chrome, profile, cdp = shot.start_chrome()
        cdp.call(
            "Page.navigate", url=base + "/health"
        )  # the first picture of a fresh Chrome can come out blank
        time.sleep(1)
        take(
            cdp, base, "/en/perks/", sessions["member"], out / "sample-perks.webp", "#results-title"
        )
        take(cdp, base, scan_path, sessions["owner"], out / "sample-scan.webp", "section.verify")
        take(cdp, base, "/en/card/", sessions["member"], out / "sample-card.webp")
    finally:
        if chrome:
            chrome.terminate()
        server.terminate()
        if profile:
            shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
