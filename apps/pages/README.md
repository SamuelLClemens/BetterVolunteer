# pages: public pages (landing, nonprofits, businesses; levels, plans, story and team in slice B3)

- Landing: `views.home` → `templates/pages/home.html`: crowd hero, "Amplify Your Altruism" and three doors (volunteers → `/opportunities/`, nonprofits → `/nonprofits/`, businesses → `/businesses/`). Styles in `static/pages/home.css`.
- Audience pages: `templates/pages/nonprofits.html` and `businesses.html` (plain templates wired in `urls.py`). Their primary action is Register once `orgs:new` exists (C2); until then it points to the pilot note.
- Shared: `templates/pages/_how.html` (volunteer steps, also used by the opportunities page). Page parts are styled in `static/css/components.css`.
- The crowd hero shows only in local development (`local-assets/hero.jpg`, gitignored) until it is licensed or faithfully recreated. Elsewhere a sky gradient stands in.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (run `uv run python scripts/i18n.py extract pages` after editing text).
- Tests: `tests/test_home.py`, `tests/test_audiences.py`.

## Change recipes
- Hero, door or section text → `templates/pages/home.html`, then extract and translate.
- Nonprofit or business page text → `templates/pages/nonprofits.html` or `businesses.html`.
- Hero and door layout → `static/pages/home.css`; cards, steps and bands → `static/css/components.css`.
