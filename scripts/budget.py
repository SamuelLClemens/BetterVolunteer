"""Performance budgets measured in headless Chrome over CDP: largest contentful paint, layout shift, page JavaScript and font bytes per script, on an emulated mid-range phone over 4G."""
# Usage: uv run python scripts/budget.py [--base URL | --serve] [--cookie NAME=VALUE] [--runs 3] [--profile 4g|slow4g] /en/ /he/
# Budgets (docs/VISION.md section 9): LCP under 2000 ms, CLS under 0.05, page JavaScript under 30 KB (vendor libraries listed apart), each script's fonts under 120 KB.
# Prints one line per page and the measured values; exits 1 when a budget is missed. The first visit is measured (cache off).

import argparse
import json
import re
import statistics
import sys
import time
from collections import defaultdict

import shot

BUDGET = {"lcp_ms": 2000, "cls": 0.05, "js_kb": 30, "font_kb": 120}
PROFILES = {  # name: (round trip ms, bytes per second down and up)
    "4g": (170, 9_000_000 // 8),
    "slow4g": (150, 1_600_000 // 8),
}
CPU_SLOWDOWN = 4  # a mid-range phone
INIT = """
window.__m = {cls: 0, lcp: 0, el: ''};
new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__m.cls += e.value; })
  .observe({type: 'layout-shift', buffered: true});
new PerformanceObserver(l => { for (const e of l.getEntries()) { window.__m.lcp = e.startTime; window.__m.el = e.element ? e.element.tagName.toLowerCase() + (e.url ? ' ' + new URL(e.url).pathname.split('/').pop() : '') : ''; } })
  .observe({type: 'largest-contentful-paint', buffered: true});
"""
RESOURCES = (
    "JSON.stringify(performance.getEntriesByType('resource').map(r => "
    "[new URL(r.name).pathname, r.encodedBodySize || r.decodedBodySize || 0]))"
)


def script_of(path):
    """The font's script: the file name without its weight."""
    name = path.rsplit("/", 1)[-1]
    name = re.sub(
        r"\.[0-9a-f]{8,}(?=\.woff2$)", "", name
    )  # the hashed names of the production build
    return re.sub(r"(-\d{3})?\.woff2$", "", name)


def measure(cdp, url):
    cdp.call("Page.navigate", url="about:blank")
    cdp.call("Page.navigate", url=url)
    ready = f"location.href === {json.dumps(url)} && document.readyState === 'complete'"
    for _ in range(300):
        if cdp.value(ready):
            break
        time.sleep(0.1)
    time.sleep(1.5)
    metrics = cdp.value("JSON.stringify(window.__m)")
    resources = json.loads(cdp.value(RESOURCES))
    js, vendor, fonts, other = 0, [], defaultdict(int), defaultdict(int)
    for path, size in resources:
        other[path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else "html"] += size
    for path, size in resources:
        if path.endswith(".js"):
            if "/vendor/" in path:
                vendor.append((path.rsplit("/", 1)[-1], size))
            else:
                js += size
        elif path.endswith(".woff2"):
            fonts[script_of(path)] += size
    data = json.loads(metrics)
    return {
        "lcp": data["lcp"],
        "el": data["el"],
        "cls": data["cls"],
        "js": js,
        "vendor": vendor,
        "fonts": dict(fonts),
        "bytes": dict(other),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--serve", action="store_true", help="start a temporary local server")
    parser.add_argument("--base", default="http://127.0.0.1:8770")
    parser.add_argument("--cookie", help="NAME=VALUE cookie for signed-in pages")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--profile", choices=sorted(PROFILES), default="4g")
    args = parser.parse_args()
    server, base = None, args.base
    if args.serve:
        port = shot.free_port()
        server, base = shot.start_server(port), f"http://127.0.0.1:{port}"
    chrome, profile, cdp = shot.start_chrome()
    failed = 0
    try:
        if args.cookie:
            name, _sep, value = args.cookie.partition("=")
            cdp.call("Network.setCookie", name=name, value=value, url=base + "/")
        latency, speed = PROFILES[args.profile]
        cdp.call("Page.enable")
        cdp.call("Network.enable")
        cdp.call("Network.setCacheDisabled", cacheDisabled=True)
        cdp.call(
            "Network.emulateNetworkConditions",
            offline=False,
            latency=latency,
            downloadThroughput=speed,
            uploadThroughput=speed,
        )
        cdp.call("Emulation.setCPUThrottlingRate", rate=CPU_SLOWDOWN)
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            width=375,
            height=812,
            deviceScaleFactor=2,
            mobile=True,
        )
        cdp.call("Page.addScriptToEvaluateOnNewDocument", source=INIT)
        print(
            f"profile {args.profile}: {latency} ms round trip, {speed * 8 / 1e6:.1f} Mbit/s, CPU x{CPU_SLOWDOWN}, 375 px wide, first visit, median of {args.runs}"
        )
        for path in args.paths:
            runs = [measure(cdp, base + path) for _ in range(args.runs)]
            lcp = statistics.median(r["lcp"] for r in runs)
            cls = statistics.median(r["cls"] for r in runs)
            last = runs[-1]
            worst_font = max(last["fonts"].values(), default=0)
            misses = []
            if lcp > BUDGET["lcp_ms"]:
                misses.append("LCP")
            if cls > BUDGET["cls"]:
                misses.append("CLS")
            if last["js"] > BUDGET["js_kb"] * 1000:
                misses.append("JS")
            if worst_font > BUDGET["font_kb"] * 1000:
                misses.append("fonts")
            failed += bool(misses)
            fonts = (
                ", ".join(f"{k} {v / 1000:.0f} KB" for k, v in sorted(last["fonts"].items()))
                or "none"
            )
            vendor = ", ".join(f"{k} {v / 1000:.0f} KB" for k, v in last["vendor"]) or "none"
            print(f"{'OVER ' + '/'.join(misses) if misses else 'ok'}  {path}")
            print(
                f"    LCP {lcp:.0f} ms (runs {', '.join(f'{r["lcp"]:.0f}' for r in runs)}; element {last['el']}; budget {BUDGET['lcp_ms']}), CLS {cls:.3f} (budget {BUDGET['cls']}), page JS {last['js'] / 1000:.1f} KB (budget {BUDGET['js_kb']})"
            )
            sizes = ", ".join(
                f"{k} {v / 1000:.0f} KB" for k, v in sorted(last["bytes"].items()) if v > 2000
            )
            print(f"    fonts loaded: {fonts}; vendor JS: {vendor}")
            print(f"    bytes on the wire by type (uncompressed on the dev server): {sizes}")
    finally:
        chrome.terminate()
        if server:
            server.terminate()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
