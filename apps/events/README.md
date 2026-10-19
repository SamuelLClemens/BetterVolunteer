# events: volunteer days, opportunities near you (list, filters, map) and the calendar (C4, C5)

- A volunteer day (`models.Event`) belongs to a nonprofit: title, a time window stored in UTC but entered and shown on the venue's clock (`timezone`), a venue with a pin (`latitude`, `longitude`) and a geofence radius (`radius_m`, 25 to 1000 m, default 150), optional places (`capacity`), and causes (`EventCause`, slugs from `data/causes.json`). `SignUp` is one person on one day; leaving deletes the row. Check-in (C7) and hours (C6) build on both.
- Pages (paths and URL names: `docs/SITEMAP.md`): `/opportunities/` list, `/opportunities/<id>/` day (join, leave, `day.ics`), `/calendar/` by month (`?month=2026-11`, `?mine=1`), and for the team `/o/<org>/manage/days/` with `new`, `<id>/` (edit, sign-ups) and `<id>/cancel/`.
- Rules in `services.py`: owners, admins and coordinators post, change and cancel (staff only look); only approved nonprofits post; a day that ended is read-only; places cannot drop below the sign-ups; joining checks cancelled, ended and full; limits `MAX_UPCOMING_PER_ORG` (100) and `MAX_UPCOMING_SIGNUPS` (30). A day of an unapproved organization is visible only to its team. Everyone on the team sees names of people signed up, never email addresses.
- Join is a POST. A visitor goes to log in with `next=<day>?join=1`; back on the page, the signed-in person taps Join once (a GET never joins, so a link cannot sign anyone up).
- Venue pin: the form takes "lat, lng" as copied from a maps app; `static/events/pin.js` adds Use my location (asked only on the tap). `geo.inside(event, lat, lng)` is the geofence test for C7; it never stores the point.
- `/opportunities/` (C5): `search.py` filters the open days from the query string (`q` words, `cause`, `place` city, `when` today, week or month on each venue's own clock, `spots=on`), in Python over at most `MAX_SCAN` (500) days and lists `MAX_SHOWN` (100); a bad value is ignored. The page is a plain GET form and a list; it works without JavaScript.
- The map is an enhancement: `static/events/map.js` reads the cards (`data-lat`, `data-lng`) and pins them, one pin per venue (a number when several days share it), so list and map cannot disagree. MapLibre (`static/events/vendor/maplibre`, self-hosted, see its README) draws OpenFreeMap tiles (no key). Only this page's policy allows `MAP_TILES_ORIGIN` (`views._map_csp`); if WebGL or the tile style fails the map hides and the list remains.
- `static/events/nearby.js`: "Closest to me" (one tap, only then the browser asks) orders the cards by distance and adds a distance filter; the position stays in the page: it is never sent, stored or logged.
- `ics.py` builds the calendar file (UTC times, folded lines); `schema.py` builds the JobPosting JSON-LD (open days only, `employmentType` VOLUNTEER).
- Causes: `data/causes.json` sits here, not in the repository's `data/`, because the Dockerfile ships only `apps/`, `config/` and `static/`. Draft until the founder confirms; `i18n.py extract events` picks up each `label`.
- Not yet: waitlists, reminders and change notices (E4), sign-up questions, minors (accounts are 18+), clustering of overlapping pins, a map to place the venue pin.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (`uv run python scripts/i18n.py extract events`). Tests: `tests/`.

## Change recipes
- A new cause → `data/causes.json`, then `i18n.py extract events` and translate.
- A new field on a day → `models.Event`, `makemigrations events`, `forms.DayForm`, `templates/events/detail.html`.
- A new filter → `search.SearchForm` and `search._matches`, then `templates/events/_filters.html`.
- A new time zone choice → `models.TIMEZONES` (labels are translated).
