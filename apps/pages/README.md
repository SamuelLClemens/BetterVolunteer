# pages: public pages (landing, nonprofits, businesses; levels, plans, story and team in slice B3)

- Landing: `views.home` → `templates/pages/home.html`: crowd hero, the slogan "Amplify Your Altruism" as the headline, one line on the outcome and three doors (volunteers → `/opportunities/` once the visitor's market has days, until then the waiting list; nonprofits → `/nonprofits/`; businesses → `/businesses/`), how it works and one closing action. Styles in `static/pages/home.css`.
- Audience pages: `templates/pages/nonprofits.html` and `businesses.html` (plain templates wired in `urls.py`). Their primary action (`_ask.html`) is Request an invitation for a visitor while sign-up is by invitation, otherwise Register (`orgs:new`); `_volunteer_link.html` is the cross-link to Explore or the waiting list.
- Shared: `templates/pages/_how.html` (volunteer steps, also used by the opportunities page). Page parts are styled in `static/css/components.css`.
- The crowd hero shows only in local development (`local-assets/hero.jpg`, gitignored) until it is licensed or faithfully recreated. Elsewhere a sky gradient stands in.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (run `uv run python scripts/i18n.py extract pages` after editing text).
- Tests: `tests/test_home.py`, `tests/test_audiences.py`.

## Change recipes
- Hero, door or section text → `templates/pages/home.html`, then extract and translate.
- Nonprofit or business page text → `templates/pages/nonprofits.html` or `businesses.html`.
- Hero and door layout → `static/pages/home.css`; cards, steps and bands → `static/css/components.css`.
