# apps/waivers notes: what C14 left for the next slice

## Shipped
- C14 (waivers, with C16 the hours download of `apps/hours`): additive migration `waivers/0001`, three new tables; one `waivers.rules.check` call added to `events.services.join`, `events.roles.join_role` and a skip in `volunteers.waiting.fill`; one template tag line on the day page.

## Carried
- Built OFF (`data/waivers.json` `enabled`, legal items 470 to 478). Smoke tests after the next deploy: the switch is off, so `/o/<org>/manage/waivers/` should answer 404.
- A volunteer already signed up is not asked again when a new version appears (item 474 b); an acceptance goes with the account on deletion (item 471).
- No age is stored, so no guardian acceptance (item 473). No menu item: the team reaches the page by its address `/o/<org>/manage/waivers/`; a link from the team's Events page or dashboard is the next small step once the switch is ON.
- A day's own `Event` form is untouched: the requirement is a `DayWaiver` row set from the waiver page.
- Training and certificate records stay out (C14 row).
- C16: `apps/hours/mydownload.py`, `/hours/download.csv`, linked from `/hours/`. The team's file is L8b's report (`apps/hours/report.py`), unchanged.
