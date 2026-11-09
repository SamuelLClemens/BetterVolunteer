# GoatCounter count.js (vendored, unmodified)

Self-hosted so the strict Content-Security-Policy needs no third-party script origin: a counted page allows only one more address, for the visit signal itself (`apps/core/analytics.py`).

- File: `count.js`, ISC licence (`LICENSE.txt`), no changes. Source: https://gc.zgo.at/count.js, fetched 2026-11-10; the same bytes as `public/count.js` in https://github.com/arp242/goatcounter at commit `478f026e` (2026-04-07, "Allow disabling sessions per hit"). The latest release, v2.7.0 (2025-12-15), ships an older copy without `no_session`; both send the same fields.
- sha256: `792b7abd26c1fb6ae62906833e09a301251e2641816e69e4f95aba518f3fe3f0` (`tests/test_analytics.py` fails if the file stops matching this line).
- What it sends: `p` path, `r` referrer, `t` title, `s` screen width, `b` bot flag, `e` event flag, `q` the page's query string (always, even when the path is set), `rnd`. `core/counter.js` runs after it and empties `q`, cuts the path at any `?` or `#`, and keeps only another website's address as the referrer.
- Page settings are written by the server into `data-goatcounter-settings`: no count on load, no click events, the page's own path.
- To upgrade: fetch the new file, diff it against this one, read the diff for new fields (look at `get_data`), update the sha256 line and the commit above, run `uv run pytest apps/core/tests/test_analytics.py` and look at one counted page in a browser's network panel (one request to the counter's address, with no `q`).
- The copyright notice in `LICENSE.txt` omits the author's email address; the full text is at https://github.com/arp242/goatcounter/blob/master/LICENSE.
