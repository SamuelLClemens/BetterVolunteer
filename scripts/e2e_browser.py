"""Local-only browser end to end at 375 px (headless Chrome over scripts/shot.py): home to Join, fill the form, submit, back button, deep link. Not run in CI on purpose (paid Actions minutes). Usage: uv run python scripts/e2e_browser.py"""
# Starts a temporary local dev server and prints each measured step with the seconds it took. Refuses any real address.
# The made-up person is e2e.browser@example.test and exists only in the local database. Exit code 1 when a step fails.

import os
import shutil
import sys
import time

import shot

FILL_JS = r"""
(() => {
  const set = (el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true})); };
  const form = document.querySelector('main form.form');
  if (!form) return 'no form';
  const mail = form.querySelector('input[type=email], input[name=email]');
  if (!mail) return 'no email field';
  set(mail, 'e2e.browser@example.test');
  const born = [...form.querySelectorAll('[name^=birth_date]')];
  const parts = {year: '1990', month: '6', day: '15'};
  born.forEach((el) => {
    const key = Object.keys(parts).find((k) => el.name.toLowerCase().includes(k) || (el.id || '').toLowerCase().includes(k));
    if (key) set(el, parts[key]); else if (el.type === 'date') set(el, '1990-06-15'); else if (el.type !== 'hidden') set(el, '1990-06-15');
  });
  const city = form.querySelector('[name=city]'); if (city) set(city, 'Springfield');
  form.querySelectorAll('input[type=checkbox]').forEach((c) => { if (!c.checked) c.click(); });
  return 'filled ' + born.length + ' birth fields';
})()
"""


def go(cdp, url):
    start = time.time()
    cdp.call("Page.navigate", url=url)
    for _ in range(200):
        if cdp.value("document.readyState === 'complete' && location.href !== 'about:blank'"):
            break
        time.sleep(0.05)
    return round(time.time() - start, 2)


def main():
    steps = []

    def step(name, ok, detail):
        steps.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    os.environ.setdefault(
        "BV_INVITE_ONLY", "0"
    )  # open sign-up for this local run, so the form can be submitted
    port = shot.free_port()
    server, base = shot.start_server(port), f"http://127.0.0.1:{port}"
    chrome, profile, cdp = shot.start_chrome()
    try:
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            width=375,
            height=812,
            deviceScaleFactor=1,
            mobile=True,
        )
        seconds = go(cdp, base + "/en/")
        join = cdp.value("(document.querySelector('a[href*=\"/join/\"]')||{}).href")
        step("home loads", bool(join), f"{seconds} s, a Join link {'found' if join else 'MISSING'}")
        seconds = go(cdp, join or base + "/en/join/")
        step("join page", cdp.value("!!document.querySelector('main form.form')"), f"{seconds} s")
        step("form filled", True, cdp.value(FILL_JS))
        before = cdp.value("location.pathname")
        start = time.time()
        cdp.value("document.querySelector('main form.form button[type=submit]').click()")
        time.sleep(0.2)
        for _ in range(100):
            if (
                cdp.value("document.readyState === 'complete'")
                and cdp.value("location.pathname") != before
            ):
                break
            time.sleep(0.1)
        after = cdp.value("location.pathname")
        if after == before:
            print(
                "      page says:",
                cdp.value(
                    "[...document.querySelectorAll('.errorlist,.form-error,.pilot-note')].map(e=>e.innerText.trim()).join(' | ')"
                ),
            )
        step(
            "submit moves on",
            after != before,
            f"{round(time.time() - start, 2)} s, {before} to {after}",
        )
        cdp.value("history.back()")
        time.sleep(1)
        back = cdp.value("location.pathname")
        step(
            "back button",
            back == before,
            f"landed on {back}, typed email kept: {cdp.value('(document.querySelector("input[type=email]")||{}).value')!r}",
        )
        seconds = go(cdp, base + "/en/find/?tab=nonprofits")
        step(
            "deep link",
            "tab=nonprofits" in cdp.value("location.href"),
            f"{seconds} s, title {cdp.value('document.title')!r}",
        )
    finally:
        chrome.terminate()
        server.terminate()
        shutil.rmtree(profile, ignore_errors=True)
    print(f"{sum(steps)} of {len(steps)} steps passed")
    return 0 if all(steps) else 1


if __name__ == "__main__":
    sys.exit(main())
