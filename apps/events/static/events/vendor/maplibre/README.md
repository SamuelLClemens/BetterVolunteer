# MapLibre GL JS 5.24.0 (vendored)

Self-hosted so the strict Content-Security-Policy needs no third-party script origin.
Source: npm `maplibre-gl@5.24.0` (BSD-3-Clause, see `LICENSE.txt`); the tarball's sha512 matched the registry's `dist.integrity` before the files were copied.

- `maplibre-gl-csp.js` and `maplibre-gl-csp-worker.js` are `dist/` files as published: the CSP build keeps its worker in a separate file, so no `blob:` worker is needed (the page calls `setWorkerUrl`). Only the trailing `//# sourceMappingURL=` comment was removed, because the hashed static files storage fails on a missing `.map` file.
- `maplibre-gl.css` is `dist/maplibre-gl.css` unchanged.
- To upgrade: download the new tarball, verify its integrity, replace the four files the same way, and look at `/en/opportunities/` in a browser.
- Tiles come from OpenFreeMap (no key); the page's CSP allows only that host (see `apps/events/views.py`).
