# events: volunteer days, opportunities near you and the calendar

- Now (A3): `views.opportunities` → `templates/events/list.html` at `/<lang>/opportunities/` (URL name `events:list`), the volunteer door's destination. Open without an account; an empty state shows until volunteer days exist.
- Next: C4 adds volunteer days (venue pin, geofence, time window), the detail page, sign-ups, ICS and `/calendar/`; C5 adds search, the map and filters to this page. Paths and URL names: `docs/SITEMAP.md`.
- Shared parts: the "How it works" steps come from `pages/_how.html`; page styles from `static/css/components.css`.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (`uv run python scripts/i18n.py extract events`).
- Tests: `tests/test_list.py`.

## Change recipes
- Opportunities page text → `templates/events/list.html`, then extract and translate.
