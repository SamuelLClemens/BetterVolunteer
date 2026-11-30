# measures: the staff measures page (ME1)

- What it is: the north star and the measures of section 13 of `docs/MASTER-PLAN.md`, for each confirmed launch metro, each beside its DRAFT target. Every figure is counted from rows already stored: no tracking, no new data, no name.
- Page: `/<lang>/measures/` (`measures:staff`). Staff only: a visitor or a member gets the same 404 a missing page gets, and staff get it too while the switch is off. Path and name: `docs/SITEMAP.md`.
- Switch: `enabled` in `data/measures.json` (DRAFT; shipped OFF). The same file holds the DRAFT targets. The floor of ten is fixed in `rules.py`.
- Entry points: `views.staff` (access), `services.page()` (the rows), `figures.for_country()` (every count, one country at a time), `catalogue.py` (labels, basis, kind and target of each measure), `rules.py` (how a figure reads: a count under ten is hidden, a share hides when either count is under ten, a median when under ten entries, and "Not measured" for data not stored).
- Metro rules: `places.py`, by the SU1 city rules of `apps/orgs/metros.py`; the metros are `launch_metros` in `data/supply.json`.
- Change recipes: a target or the switch, edit `data/measures.json`. A new measure, add a `Measure` in `catalogue.py`, a function in `hours.py`, `days.py` or `people.py`, and its key in `figures.py`; then a test in `tests/`. New wording, `scripts/i18n.py extract measures`, then `todo`, `fill` (never with `*`) and `compile`.
- Notes and the definitions in use: `NOTES.md`. Tests: `tests/` (access, coverage, the floor over a sweep, and the figures against seeded rows).
- Impact and Donate (DN1): `/<lang>/impact/` (`measures:impact`), public; totals of the visitor's country from `totals.py` (the staff functions summed), shaped by `impact.py` (floor, partners; no hour has a money value), the Donate button behind `donate_enabled` in `data/impact.json` (OFF; `impact_config.py`); notes: `NOTES.md`.
