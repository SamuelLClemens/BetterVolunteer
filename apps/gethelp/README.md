# gethelp: services on nonprofit pages and the Get help search (NP3; both parts OFF)

What a nonprofit lists (its services: what, who may use it, languages, accessibility, how to reach it) and what a visitor finds by need, area, language and accessibility. Paths and names: `docs/SITEMAP.md`. Two switches in `data/gethelp.json` (DRAFT, both OFF; legal item 91, items 182 to 186 and owner questions 187 and 188 in `docs/PLAN.md`); the sandbox forces them ON (`data/sandbox/overrides.json`).

- Switches, limits and lists (`config.py`): `services_enabled` (items 91 (a), 182 to 185, 187), `search_enabled` (91 (b), 184 to 186, 188; it needs `services_enabled` too), `max_services`, `max_results`, `stale_days`; the lists `needs`, `languages` and `access` (a key is saved on each service: never reuse one) and each country's `crisis` lines.
- Data (`models.py`): `HelpService`, one row for each service of one nonprofit; `source` is the nonprofit's own words or a row staff copied from public sources (with its address); `hidden` is staff's. No street address is stored.
- Rules (`services.py`): owners and admins list, change and remove; at most `max_services`; plain text within limits; a way to reach the nonprofit; keys from the lists. `forms.py` only declares the fields.
- Pages: `manageviews.py` (the team's list and form, `/o/<org>/manage/help/`), `views.py` (the public search, `/get-help/`), `search.py` (the query; areas from `apps/orgs/metros.py`), `listing.py` (one listing and its marking line), `public.py` (the section of a nonprofit's page). Tags: `{% services_section org %}`, `{% help_link org %}`, `{% help_styles org %}`, `{% footer_link %}`.
- Never: a visit counter, a cookie, a database write or a logged choice on the search; a sponsor or payment beside a listing; a check of what a nonprofit writes.
- Tests: `tests/` (config, rules, search, pages, privacy, nonprofit page, manage, admin) and `apps/sandbox/tests/test_seed_np3.py`. Notes for the next slices: `NOTES.md`.
