# home: the signed-in member's start page

- Now (C1): `views.index` → `templates/home/index.html` at `/<lang>/home/` (URL name `home:index`). Needs a login; anonymous visitors go to `accounts:login?next=`. A signed-in `/` redirects here (`apps/pages/views.py`).
- Cards for Now, Next, hours and level show honest empty states. Each is filled by its slice: check-in (C7), calendar (C4), hours (C6), levels (C9); suggestions (C12) and the feed (E2) follow.
- Organisation owners start on their dashboard (C2): change `apps/accounts/services.py:start_url`.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (`uv run python scripts/i18n.py extract home`).
- Tests: `tests/test_home.py`.
