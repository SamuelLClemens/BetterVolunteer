# core: app shell, navigation per context, languages, health check and security headers

- Shell templates in `templates/core/`: `base.html` (page skeleton), `_header.html`, `_lang_switcher.html`, `_bottombar.html` (phones), `_footer.html`, `_icon.html` (an icon from the sprite).
- Styles: `shell.css` (bars, footer), `menu.css` (popover and account menus, notices); design tokens in `static/css/tokens.css` (OKLCH, `light-dark()`, hex fallback), fonts in `fonts.css` (files in `static/fonts/`), shared parts in `components.css` and `parts.css`.
- Colour maths and contrast: `colour.py` (used by `tests/test_tokens.py`, `tests/test_legacy_colours.py` and the style guide). The page head, band and hero are dark in both themes: the last rule of `tokens.css` gives them the `--dark-*` colours as plain values, because a browser without `light-dark()` (Safari and Chrome before 2024) would otherwise draw dark ink on them; a new dark region goes in that rule, never a bare `color-scheme: dark`. Icons: `static/core/img/icons.svg` (Lucide, ISC).
- Style guide: `styleguide.py`, `views.styleguide` at `/styleguide/` (staff only, 404 otherwise), `styleguide.css`; shows every part in light, dark, LTR and RTL.
- Navigation: `nav.py` holds the items for each context (visitor, member, nonprofit, business), following `docs/SITEMAP.md`. An item shows only once its URL name exists, so slices that build a page never edit navigation. The context comes from the URL: organisation manage views set `request.org` (slice C2).
- Context: `context.py` gives every template `nav_top` (wide-screen header), `nav_bar` (phone bottom bar, empty until it has two items), `alternates` (this page in every language) and `lang_short`.
- Security: `middleware.py` sets Permissions-Policy; CSP and the other headers are in `config/settings/base.py`.
- Health check: `views.health` at `/health` (outside language prefixes; exempt from the HTTPS redirect).
- Interim logo: `static/core/img/logo-interim.png` (header and favicon use the 96 px copy `logo-interim-96.png`) until the SVG redraw (slice B1).
- Home screen: `base.html` links `apple-touch-icon.png` (180 px) and `/manifest.webmanifest` (`views.manifest`, outside language prefixes) and sets the app title, so a saved shortcut is always "Better Volunteer" with the logo, whichever page was open. Icons (180, 192, 512 px, opaque white) are cut from the logo by `scripts/make_icons.py`; rerun it when the logo changes (slice B1). A phone keeps the old icon until the shortcut is deleted and added again.
- Backups: `backup.py` (dump with manifest, scratch-database restore drill, delivery to a folder or `gs://` bucket) behind `manage.py backup_data` and `manage.py restore_check`; run by the deploy before each migration and nightly (docs/OPS.md, Backups). Tests: `tests/test_backup.py`.
- Tests: `tests/test_shell.py`, `tests/test_tokens.py`, `tests/test_styleguide.py`, `tests/test_homescreen.py`, `tests/test_nav.py` (with `tests/future_urls.py`, stand-ins for pages later slices build; every test URL map includes the manifest because the page head links it).

## Change recipes
- Move, rename or add a navigation item → `nav.py` and the table in `docs/SITEMAP.md` (icon names: the ids in `icons.svg` without `i-`, listed at `/styleguide/`).
- Change the header, bottom bar or footer → the matching `_*.html` partial and `shell.css`.
- Change a colour, size or radius → `static/css/tokens.css`, then update the hex fallback block at the end of the file to match the light theme (and its dark-mode block the dark one) and run `pytest apps/core/tests/test_tokens.py` (it measures contrast and gamut and compares the fallback with the light theme).
- Add a shared part → `static/css/parts.css`, then show it in `templates/core/_sg_parts.html`.
