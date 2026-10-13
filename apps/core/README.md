# core: app shell, navigation per context, languages, health check and security headers

- Shell templates in `templates/core/`: `base.html` (page skeleton), `_header.html`, `_lang_switcher.html`, `_bottombar.html` (phones), `_footer.html`, `_icon.html` (inline SVG icons).
- Styles: `static/core/shell.css` (tokens come from `static/css/tokens.css`; shared page parts from `static/css/components.css`).
- Navigation: `nav.py` holds the items for each context (visitor, member, nonprofit, business), following `docs/SITEMAP.md`. An item shows only once its URL name exists, so slices that build a page never edit navigation. The context comes from the URL: organisation manage views set `request.org` (slice C2).
- Context: `context.py` gives every template `nav_top` (wide-screen header), `nav_bar` (phone bottom bar, empty until it has two items), `alternates` (this page in every language) and `lang_short`.
- Security: `middleware.py` sets Permissions-Policy; CSP and the other headers are in `config/settings/base.py`.
- Health check: `views.healthz` at `/healthz` (outside language prefixes; exempt from the HTTPS redirect).
- Interim logo: `static/core/img/logo-interim.png` until the SVG redraw (slice B1).
- Tests: `tests/test_shell.py`, `tests/test_nav.py` (with `tests/future_urls.py`, stand-ins for pages later slices build).

## Change recipes
- Move, rename or add a navigation item → `nav.py` and the table in `docs/SITEMAP.md` (icons: home, info, heart, compass, calendar, gift, user, check, people, store, scan, pen, login, chevron in `_icon.html`).
- Change the header, bottom bar or footer → the matching `_*.html` partial and `shell.css`.
