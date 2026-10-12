# core: app shell, navigation, languages, health check and security headers

- Shell templates in `templates/core/`: `base.html` (page skeleton), `_header.html`, `_lang_switcher.html`, `_bottombar.html` (phones), `_footer.html`, `_icon.html` (inline SVG icons).
- Styles: `static/core/shell.css` (tokens come from `static/css/tokens.css`).
- Navigation: `nav.py` (one entry per item; labels are translated).
- Context: `context.py` gives every template `nav`, `alternates` (this page in every language) and `lang_short`.
- Security: `middleware.py` sets Permissions-Policy; CSP and the other headers are in `config/settings/base.py`.
- Health check: `views.healthz` at `/healthz` (outside language prefixes; exempt from the HTTPS redirect).
- Interim logo: `static/core/img/logo-interim.png` until the SVG redraw (slice B1).
- Tests: `tests/test_shell.py`.

## Change recipes
- Add a navigation item → `nav.py` (icon names: home, info, heart, globe in `_icon.html`).
- Change the header, bottom bar or footer → the matching `_*.html` partial and `shell.css`.
