"""Tap-target and keyboard audit at 375 px over the 15 main pages, with headless Chrome (stdlib only, reuses scripts/shot.py)."""
# Usage: uv run python scripts/tap_audit.py [--serve] [--base http://127.0.0.1:8770] [--width 375] [--min 44] [--floor 24] [--tabs 80]
# Tap targets: every visible link, button, field, select, summary and role=button box is measured; under --min px in
# either direction is a failure. A link inside running text is exempt from --min (WCAG 2.5.8 inline exception) and is only counted, but no target at all may be under --floor.
# Keyboard: Tab is pressed up to --tabs times; a failure is focus that lands on an element earlier in the page than the
# last one, on an invisible element, with no visible focus style, or an element that sets a positive tabindex.
# Exit code 1 when any failure is found. Run against a local or sandbox server only, never production.

import argparse
import json
import shutil
import sys
import time

import shot

PAGES = [
    "/en/",
    "/en/find/",
    "/en/find/?tab=nonprofits",
    "/en/find/?tab=perks",
    "/en/calendar/",
    "/en/opportunities/",
    "/en/nonprofits/",
    "/en/businesses/",
    "/en/levels/",
    "/en/plans/",
    "/en/login/",
    "/en/join/",
    "/en/waitlist/",
    "/en/waitlist/partner/",
    "/en/privacy/",
    "/en/get-help/",
]

MEASURE_JS = r"""
(min, floor) => {
  const sel = 'a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=tab], [role=link], [tabindex]:not([tabindex="-1"])';
  const out = [], seen = new Set();
  const describe = (el) => {
    const id = el.id ? '#' + el.id : '';
    const cls = (el.getAttribute('class') || '').trim().split(/\s+/).slice(0, 2).join('.');
    const text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 30);
    return el.tagName.toLowerCase() + id + (cls ? '.' + cls : '') + (text ? ' "' + text + '"' : '');
  };
  for (let el of document.querySelectorAll(sel)) {
    // a checkbox or radio is tapped through its label: measure the larger of the two
    let target = el;
    if (el.matches('input[type=checkbox],input[type=radio]')) {
      const lab = el.closest('label') || (el.id && document.querySelector('label[for="' + CSS.escape(el.id) + '"]'));
      if (lab) target = lab;
    }
    if (seen.has(target)) continue;
    seen.add(target);
    const st = getComputedStyle(target);
    if (st.visibility === 'hidden' || st.display === 'none') continue;
    const r = target.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (el.disabled) continue;
    // skip-links that show only on focus sit off screen
    if (r.bottom < 0 || r.right < 0) continue;
    let inline = false;
    if (target.tagName === 'A' && st.display === 'inline') {
      const p = target.closest('p, li, dd, td, span, small, label');
      if (p && p !== target && (p.textContent || '').trim().length > (target.textContent || '').trim().length + 3) inline = true;
    }
    out.push({el: describe(target), w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10,
              small: r.width < min || r.height < min, inline,
              floor: r.width < floor || r.height < floor});
  }
  return out;
}
"""

FOCUS_JS = r"""
(() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const r = el.getBoundingClientRect();
  const st = getComputedStyle(el);
  const outline = st.outlineStyle !== 'none' && parseFloat(st.outlineWidth) > 0;
  const shadow = st.boxShadow !== 'none';
  const id = el.id ? '#' + el.id : '';
  const cls = (el.getAttribute('class') || '').trim().split(/\s+/).slice(0, 2).join('.');
  const text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 30);
  window.__prev = window.__prev || null;
  const order = window.__prev ? (window.__prev.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING ? 1 : (window.__prev === el ? 0 : -1)) : 1;
  window.__prev = el;
  return {el: el.tagName.toLowerCase() + id + (cls ? '.' + cls : '') + (text ? ' "' + text + '"' : ''),
          visible: r.width > 0 && r.height > 0 && st.visibility !== 'hidden',
          ring: outline || shadow, order, tabindex: el.tabIndex, x: Math.round(r.x), y: Math.round(r.y + scrollY)};
})()
"""

POSITIVE_JS = "[...document.querySelectorAll('[tabindex]')].filter(e => e.tabIndex > 0).map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : ''))"


def key(cdp, name, code, vk):
    for kind in ("keyDown", "keyUp"):
        cdp.call("Input.dispatchKeyEvent", type=kind, key=name, code=code, windowsVirtualKeyCode=vk)


def audit_page(cdp, base, path, width, minimum, tabs, floor=24):
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        width=width,
        height=812,
        deviceScaleFactor=1,
        mobile=True,
    )
    cdp.call("Page.navigate", url="about:blank")
    url = base + path
    cdp.call("Page.navigate", url=url)
    for _ in range(150):
        if cdp.value("document.readyState === 'complete' && location.href !== 'about:blank'"):
            break
        time.sleep(0.1)
    cdp.value(shot.EAGER_JS)
    cdp.value(shot.WAIT_JS, wait=True)
    status = cdp.value("document.title")
    boxes = cdp.value(f"({MEASURE_JS})({minimum}, {floor})") or []
    small = [b for b in boxes if b["small"] and not b["inline"]]
    # The WCAG 2.5.8 floor: no target is under it, an inline link included.
    below_floor = [b for b in boxes if b["floor"] and b not in small]
    exempt = [b for b in boxes if b["small"] and b["inline"]]
    focus_issues = []
    cdp.value(
        "window.__prev = null; document.activeElement && document.activeElement.blur(); scrollTo(0, 0)"
    )
    last = first = None
    for _ in range(tabs):
        key(cdp, "Tab", "Tab", 9)
        state = cdp.value(FOCUS_JS)
        if state is None:  # focus left the page (browser chrome): the loop is complete
            break
        if first is None:
            first = state["el"]
        elif state["el"] == first:  # focus wrapped round to the start: the page is complete
            break
        if (
            last is not None
            and state["el"] == last["el"]
            and state["x"] == last["x"]
            and state["y"] == last["y"]
        ):
            continue
        if not state["visible"]:
            focus_issues.append(f"focus on an invisible element: {state['el']}")
        if not state["ring"]:
            focus_issues.append(f"no visible focus style: {state['el']}")
        if state["order"] < 0:
            focus_issues.append(f"focus jumped back in the page: {state['el']}")
        last = state
    for name in cdp.value(POSITIVE_JS) or []:
        focus_issues.append(f"positive tabindex: {name}")
    return {
        "path": path,
        "title": status,
        "controls": len(boxes),
        "small": small,
        "inline_exempt": exempt,
        "below_floor": below_floor,
        "focus": focus_issues,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--serve", action="store_true", help="start a temporary local server for this run"
    )
    parser.add_argument("--base", default="http://127.0.0.1:8770")
    parser.add_argument("--width", type=int, default=375)
    parser.add_argument("--min", type=int, default=44, dest="minimum")
    parser.add_argument(
        "--floor", type=int, default=24, help="WCAG 2.5.8 floor in px, also for inline links"
    )
    parser.add_argument("--tabs", type=int, default=80)
    parser.add_argument("--json", help="also write the full result to this file")
    parser.add_argument("paths", nargs="*", help="pages to audit (default: the 15 main pages)")
    args = parser.parse_args()
    if (
        "nomadic" in args.base
        or "bettervolunteer.org" in args.base
        or "bettervolunteer.com" in args.base
    ):
        sys.exit("Refusing to audit a production address: use a local or sandbox server.")
    server, base = None, args.base
    if args.serve:
        port = shot.free_port()
        server, base = shot.start_server(port), f"http://127.0.0.1:{port}"
    chrome, profile, cdp = shot.start_chrome()
    results = []
    try:
        for path in args.paths or PAGES:
            results.append(
                audit_page(cdp, base, path, args.width, args.minimum, args.tabs, args.floor)
            )
    finally:
        chrome.terminate()
        if server:
            server.terminate()
        shutil.rmtree(profile, ignore_errors=True)
    total_small = total_focus = total_floor = 0
    for r in results:
        total_small += len(r["small"])
        total_focus += len(r["focus"])
        total_floor += len(r["below_floor"])
        print(
            f"{r['path']}  controls {r['controls']}, under {args.minimum} px: {len(r['small'])}, "
            f"inline links exempt: {len(r['inline_exempt'])}, focus issues: {len(r['focus'])}  [{r['title']}]"
        )
        for b in r["small"]:
            print(f"    SMALL {b['w']} x {b['h']}  {b['el']}")
        for b in r["below_floor"]:
            print(f"    FLOOR {b['w']} x {b['h']}  {b['el']}")
        for issue in r["focus"]:
            print(f"    FOCUS {issue}")
    print(
        f"TOTAL pages {len(results)}, targets under {args.minimum} px: {total_small}, focus issues: {total_focus}, under the {args.floor} px floor: {total_floor}"
    )
    if args.json:
        with open(args.json, "w") as handle:
            json.dump(results, handle, indent=1)
    return 1 if total_small or total_focus or total_floor else 0


if __name__ == "__main__":
    sys.exit(main())
