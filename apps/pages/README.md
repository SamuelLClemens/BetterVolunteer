# pages: public pages (landing, nonprofits, businesses, privacy; about, terms, accessibility, contact behind switches)

- Landing: `views.home` → `templates/pages/home.html`: crowd hero, the slogan "Amplify Your Altruism" as the headline, one line on the outcome and three doors (volunteers → `/opportunities/` once the visitor's market has days, until then the waiting list; nonprofits → `/nonprofits/`; businesses → `/businesses/`), how it works and one closing action. Styles in `static/pages/home.css`.
- Audience pages: `templates/pages/nonprofits.html` (`views.nonprofits`, L8a: the search for your own nonprofit first, then the real count, the claim steps and one primary action) and `businesses.html` (`views.businesses`, L6a: the 5% offer, sample screens, real counts above the floors of `data/business_offer.json`, the founding-partner form; see NOTES.md). Their primary action (`_ask.html`) is Request an invitation for a visitor while sign-up is by invitation, otherwise Register (`orgs:new`); `_volunteer_link.html` is the cross-link to Explore or the waiting list.
- Other opportunities (R1a): `elsewhere.py`, `views.other_opportunities` → `templates/pages/other_opportunities.html`; data in `data/external-links.json` and `data/national-days.json`, each behind an OFF `enabled` switch (the page is a 404 while both are off).
- Shared: `templates/pages/_how.html` (volunteer steps, also used by the opportunities page). Page parts are styled in `static/css/components.css`.
- The crowd hero shows only in local development (`local-assets/hero.jpg`, gitignored) until it is licensed or faithfully recreated. Elsewhere a sky gradient stands in.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (run `uv run python scripts/i18n.py extract pages` after editing text).
- Tests: `tests/test_home.py`, `tests/test_audiences.py`, `tests/test_nonprofit_door.py`, `tests/test_business_page.py`, `tests/test_other_opportunities.py`.

## Change recipes
- Hero, door or section text → `templates/pages/home.html`, then extract and translate.
- Nonprofit or business page text → `templates/pages/nonprofits.html` or `businesses.html`; the offer card → `_offer.html`; counts and floors → `offer.py`, `data/business_offer.json`; sample screens → `scripts/sample_shots.py`.
- Hero and door layout → `static/pages/home.css`; cards, steps and bands → `static/css/components.css`.
- Pages that wait for sign-off (L6b): `public.py` reads `data/about.json` and `data/legal.json`; each page shows only with its `enabled` switch on and complete data, otherwise 404 and in no footer or sitemap. Contact messages: `ContactMessage` in the admin.
