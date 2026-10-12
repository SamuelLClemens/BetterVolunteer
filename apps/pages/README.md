# pages: public pages (home now; audiences, levels, plans, story and team in slice B3)

- Home: `views.home` → `templates/pages/home.html`; styles in `static/pages/home.css`.
- The crowd hero shows only in local development (`local-assets/hero.jpg`, gitignored) until it is licensed or faithfully recreated. Elsewhere a sky gradient stands in.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (run `uv run python scripts/i18n.py extract pages` after editing text).
- Tests: `tests/test_home.py`.

## Change recipes
- Hero or section text → `templates/pages/home.html`, then extract and translate.
- Hero, card or step layout → `static/pages/home.css`.
