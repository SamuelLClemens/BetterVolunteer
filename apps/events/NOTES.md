# apps/events notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- C4 (volunteer days, PR 10)
- C5 (nearby list, filters and map at `/opportunities/`, PR 11)
- calendar grid (`/calendar/` is a real month table, PR 15, see below)

## Carried
- Carried from C4: `apps/events/data/causes.json` is DRAFT (founder to confirm) and sits in `apps/` because the Dockerfile ships only `apps/`, `config/` and `static/`: the root `data/` folder is now copied into the image (PR 17), ready for C9 (`levels.json`) and D1 (`plans.json`). Volunteers get no reminder or change notice until E4; joining after login takes one tap (a GET never joins); the pin is typed or taken with Use my location (no click-on-map picker yet); `events` strings are untranslated outside English until T1.
- Carried from C5: the page's policy alone allows `https://tiles.openfreemap.org` (a third party sees the visitor's address and viewed area: legal item 5); MapLibre 5.24.0 is vendored in `apps/events/static/events/vendor/maplibre` (its README has the upgrade steps); search runs in Python over at most 500 open days (move it into the database if a pilot posts more); pins close together are not clustered; "Closest to me" keeps the position in the page and sends nothing; `events` strings stay English outside T1; `scripts/shot.py --ready '<js>'` waits for pages that draw late.
- Carried from the calendar grid: `/calendar/` always shows the month table (weekday headings, every date, today marked, previous, next and Today links, List and Month views, `?month=&day=&view=&mine=`); months run 12 back to 24 forward from today and others redirect. Week start constant `SUNDAY_FIRST` in `apps/events/monthgrid.py`. "Today" is the server date (UTC) while each day sits on its venue's clock, so near midnight in Israel or the USA today can be off by a few hours (a browser-side fix would need JavaScript). A cancelled day is listed on its date but not counted in the cell. Its new strings stay English outside T1; weekday and month names come from Django. Choosing a date jumps to the day list (`#day-panel`); no cap on days per month yet.
