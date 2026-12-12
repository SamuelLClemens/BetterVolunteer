"""Measuring tool of the whole-site design study (BV-DESIGN1, shipped by BV-UI1): per page and width, the distinct font sizes, tap targets under 44 px, text under 4.5:1, sideways scroll, page height and filled buttons in the first screen, in headless Chrome over the DevTools protocol. English and Hebrew by `--langs`. Run it against a local server, never a live site (it would count a visit)."""

# Usage: uv run python scripts/ui_measure.py --base http://127.0.0.1:8770 [--serve] [--widths 375,1280] [--langs en,he]
#        [--themes light] [--cookie NAME=VALUE] [--signin PERSON] [--shots DIR] [PATH ...]   (PATH like /en/find/; the language segment is swapped per --langs)
# Prints one line per page, width, language and theme, then a JSON file (--json) for comparing a run with the baseline.
# One run at a time: it waits until the machine load is under 20 and no other headless Chrome runs.

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shot  # noqa: E402
import tap_audit  # noqa: E402

SIGNIN_JS = (
    "(() => { const i = [...document.querySelectorAll('input[name=person]')].find(x => x.value === %s);"
    " if (!i) return false; i.form.querySelector('button[type=submit]').click(); return true; })()"
)
DEFAULT_PATHS = ["/en/", "/en/find/", "/en/join/", "/en/settings/", "/en/levels/", "/en/privacy/"]

HIDE_JS = r"""
(() => {
  const sels = ['.sandbox-banner', '#sandbox-banner', '#onetrust-consent-sdk', '#onetrust-banner-sdk', '#CybotCookiebotDialog',
    '.cky-consent-container', '#didomi-host', '#usercentrics-root', '.cookie-banner', '#cookie-banner', '[id*=cookie-law]',
    '#truste-consent-track', '.osano-cm-window', '#ccc', '.cc-window', '#cookiescript_injected', '.fc-consent-root'];
  let n = 0;
  for (const s of sels) for (const e of document.querySelectorAll(s)) { e.remove(); n++; }
  document.documentElement.style.overflow = ''; document.body.style.overflow = '';
  return n;
})()
"""

MEASURE_JS = r"""
((foldH) => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', {willReadFrequently: true});
  const cache = new Map();
  const rgba = (s) => {
    if (cache.has(s)) return cache.get(s);
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = 'rgba(0,0,0,0)'; cx.fillStyle = s; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data; const v = [d[0], d[1], d[2], d[3] / 255];
    cache.set(s, v); return v;
  };
  const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const blend = (top, bot) => { const a = top[3]; return [top[0]*a + bot[0]*(1-a), top[1]*a + bot[1]*(1-a), top[2]*a + bot[2]*(1-a), 1]; };
  const hex = (c) => '#' + c.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
  const visible = (el) => {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || st.visibility === 'collapse') return false;
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) return false;
    if (st.clip === 'rect(0px, 0px, 0px, 0px)' || st.clipPath === 'inset(50%)') return false;
    for (let p = el; p && p.nodeType === 1; p = p.parentElement) { if (parseFloat(getComputedStyle(p).opacity) === 0) return false; }
    return true;
  };
  // the effective background under an element: walk up, blend translucent layers; an image or gradient first = unknown
  const bgOf = (el) => {
    const layers = [];
    for (let p = el; p && p.nodeType === 1; p = p.parentElement) {
      const st = getComputedStyle(p);
      if (st.backgroundImage && st.backgroundImage !== 'none') return null;
      const c = rgba(st.backgroundColor);
      if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    let base = [255, 255, 255, 1];
    if (!layers.length || layers[layers.length - 1][3] < 1) {
      const root = rgba(getComputedStyle(document.documentElement).backgroundColor);
      if (root[3] >= 1) base = root;
    } else base = layers.pop();
    for (let i = layers.length - 1; i >= 0; i--) base = blend(layers[i], base);
    return base;
  };
  const opac = (el) => { let o = 1; for (let p = el; p && p.nodeType === 1; p = p.parentElement) o *= parseFloat(getComputedStyle(p).opacity); return o; };
  const sizes = new Map(), fg = new Set(), bg = new Set(), fails = [], unknown = [];
  let textEls = 0;
  const all = document.body.querySelectorAll('*');
  for (const el of all) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'SVG', 'svg'].includes(el.tagName)) continue;
    const st = getComputedStyle(el);
    const c = rgba(st.backgroundColor);
    if (c[3] > 0 && visible(el)) bg.add(hex(c));
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (!own || !visible(el)) continue;
    textEls++;
    const fs = Math.round(parseFloat(st.fontSize) * 2) / 2;
    sizes.set(fs, (sizes.get(fs) || 0) + 1);
    let f = rgba(st.color); f = [f[0], f[1], f[2], f[3] * opac(el)];
    const b = bgOf(el);
    const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim().replace(/\s+/g, ' ').slice(0, 40);
    if (!b) { unknown.push(text); continue; }
    const f2 = f[3] < 1 ? blend(f, b) : f;
    fg.add(hex(f2));
    const r = ratio(f2, b);
    if (r < 4.5) fails.push({t: text, r: Math.round(r * 100) / 100, fg: hex(f2), bg: hex(b), fs});
  }
  // filled buttons: a, button, submit with an opaque background that stands out 3:1 from what is under it, 32 px tall or more
  const filled = [];
  for (const el of document.querySelectorAll('a[href], button, input[type=submit], input[type=button], [role=button]')) {
    if (!visible(el)) continue;
    const st = getComputedStyle(el); const c = rgba(st.backgroundColor);
    const r = el.getBoundingClientRect();
    if (c[3] < 1 || r.height < 32) continue;
    const under = el.parentElement ? bgOf(el.parentElement) : [255, 255, 255, 1];
    if (!under || ratio(c, under) < 3) continue;
    filled.push({t: (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 30),
                 y: Math.round(r.top + scrollY), h: Math.round(r.height), bg: hex(c)});
  }
  return {
    title: document.title.slice(0, 60), lang: document.documentElement.lang, dir: document.documentElement.dir || getComputedStyle(document.documentElement).direction,
    height: document.documentElement.scrollHeight, sideways: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    textEls, fontSizes: [...sizes.entries()].sort((a, b) => a[0] - b[0]), nFont: sizes.size,
    nFg: fg.size, nBg: bg.size,
    contrastFails: fails.length, failSamples: fails.slice(0, 8), contrastUnknown: unknown.length,
    filled: filled.length, filledFold: filled.filter(f => f.y < foldH).length,
  };
})
"""


def chrome_busy(own):
    out = subprocess.run(
        ["pgrep", "-f", "Google Chrome.*--headless"], capture_output=True, text=True
    ).stdout.split()
    return [p for p in out if int(p) not in own]


def wait_machine():
    for _ in range(80):
        load = os.getloadavg()[0]
        busy = chrome_busy(set())
        if load <= 20 and not busy:
            return
        print(f"waiting: load {load:.1f}, other headless chrome {len(busy)}", flush=True)
        time.sleep(15)
    raise SystemExit("machine stayed busy")


def go(cdp, url, width, height, theme):
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        width=width,
        height=height,
        deviceScaleFactor=1,
        mobile=width < 768,
    )
    cdp.call(
        "Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}]
    )
    cdp.call("Page.navigate", url="about:blank")
    cdp.call("Page.navigate", url=url)
    for _ in range(300):
        if cdp.value("document.readyState === 'complete' && location.href !== 'about:blank'"):
            break
        time.sleep(0.1)
    time.sleep(1.5)
    cdp.value(shot.EAGER_JS)
    try:
        cdp.value(
            "Promise.race([" + shot.WAIT_JS + ", new Promise(r => setTimeout(r, 8000))])", wait=True
        )
    except Exception:  # noqa: BLE001, S110  # a page that never settles is measured as it stands
        pass


def snap(cdp, path, width, height):
    clip = {"x": 0, "y": 0, "width": width, "height": height, "scale": 1}
    path.write_bytes(
        base64.b64decode(
            cdp.call("Page.captureScreenshot", format="png", clip=clip, captureBeyondViewport=True)[
                "data"
            ]
        )
    )


def measure(cdp, url, width, theme, shots, tag):
    fold_h = 667 if width < 768 else 800
    go(cdp, url, width, fold_h, theme)
    cdp.value(HIDE_JS)
    time.sleep(0.3)
    result = cdp.value(f"({MEASURE_JS})({fold_h})") or {}
    boxes = cdp.value(f"({tap_audit.MEASURE_JS})(44)") or []
    small = [b for b in boxes if b["small"] and not b["inline"]]
    result.update(
        url=url,
        width=width,
        theme=theme,
        tapSmall=len(small),
        tapInline=sum(1 for b in boxes if b["inline"]),
        tapSamples=[f"{b['el']} {b['w']}x{b['h']}" for b in small[:8]],
    )
    if shots:
        slug = re.sub(r"[^a-z0-9]+", "_", url.split("://", 1)[1].lower()).strip("_")[:80]
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            width=width,
            height=min(int(result.get("height") or fold_h), 6000),
            deviceScaleFactor=1,
            mobile=width < 768,
        )
        cdp.value(
            "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))", wait=True
        )
        snap(
            cdp,
            Path(shots) / f"{tag}-{slug}-{width}-{theme}.png",
            width,
            min(int(result.get("height") or fold_h), 6000),
        )
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*", default=DEFAULT_PATHS)
    ap.add_argument("--base", default="http://127.0.0.1:8770")
    ap.add_argument(
        "--serve", action="store_true", help="start a temporary local server for this run"
    )
    ap.add_argument("--widths", default="375,1280")
    ap.add_argument(
        "--langs", default="en", help="comma list, e.g. en,he; swaps the first path segment"
    )
    ap.add_argument("--themes", default="light")
    ap.add_argument(
        "--cookie", action="append", default=[], help="NAME=VALUE, e.g. a session, or bv_market=IL"
    )
    ap.add_argument("--signin", help="sandbox person key to sign in as first (/sandbox/ only)")
    ap.add_argument("--shots", help="folder for full-page screenshots")
    ap.add_argument("--tag", default="run")
    ap.add_argument("--json", help="write every result to this file")
    a = ap.parse_args()
    if a.shots:
        Path(a.shots).mkdir(parents=True, exist_ok=True)
    wait_machine()
    server, base = None, a.base
    if a.serve:
        port = shot.free_port()
        server, base = shot.start_server(port), f"http://127.0.0.1:{port}"
    chrome, profile, cdp = shot.start_chrome()
    rows = []
    try:
        for c in a.cookie:
            name, _s, value = c.partition("=")
            cdp.call("Network.setCookie", name=name, value=value, url=base + "/")
        if a.signin:
            go(cdp, base + "/sandbox/", 1280, 900, "light")
            cdp.value(SIGNIN_JS % json.dumps(a.signin))
            time.sleep(2.5)
        for path in a.paths:
            for lang in a.langs.split(","):
                swapped = (
                    re.sub(r"^/[a-z-]+/", f"/{lang}/", path)
                    if re.match(r"^/[a-z-]+/", path)
                    else path
                )
                for width in (int(w) for w in a.widths.split(",")):
                    for theme in a.themes.split(","):
                        m = measure(cdp, base + swapped, width, theme, a.shots, a.tag)
                        m["lang"] = lang
                        rows.append(m)
                        print(
                            f"{width:>4} {lang} {theme:<5} {swapped:<22} fonts {m.get('nFont')} | tap<44 {m['tapSmall']} | text<4.5 {m.get('contrastFails')} (unknown {m.get('contrastUnknown')}) | sideways {m.get('sideways')} | filled in first screen {m.get('filledFold')} | height {m.get('height')}",
                            flush=True,
                        )
    finally:
        chrome.terminate()
        try:
            chrome.wait(10)
        except Exception:  # noqa: BLE001
            chrome.kill()
        shutil.rmtree(profile, ignore_errors=True)
        if server:
            server.terminate()
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
