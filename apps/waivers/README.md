# waivers: a nonprofit's waiver versions that a day can require (C14)

- `models.Waiver` is one numbered version (highest = current; earlier ones and their acceptances stay), `DayWaiver` a row for each day that requires the current version, `Acceptance` one volunteer's acceptance (typed full name, typed date, saved time; one for each person and version).
- Rules in `rules.py`: `publish` and `set_required` (owners and admins only), `accept` (current version only, a full name, today's date within one day), `needed`, `accepted`, `check`. `check` runs in `events.services.join`, `events.roles.join_role` and `volunteers.waiting.fill`, so every way of joining is covered; crews and buddies join through `events.join`.
- Pages (paths and names: `docs/SITEMAP.md`): `/opportunities/<id>/waiver/` for the volunteer, `/o/<org>/manage/waivers/` for the team. A day's page shows the notice through `{% waiver_panel event %}`.
- OFF behind `enabled` in `data/waivers.json`: nothing is asked or refused and every page is 404 (`docs/SWITCHES.md`). Legal items 470 to 478. "Download my data" includes acceptances.
- Tests: `tests/`. Notes: `NOTES.md`.
