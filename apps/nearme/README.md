# nearme: find nonprofits, volunteer days and Perks by cause and distance (N1, N2)

- Page: `/near-me/` (`nearme:search`), a plain GET form (show: nonprofits, days or Perks; cause, a typed US ZIP or city / Israeli city, distance); a 404 while `enabled` is false in `data/nearme.json`. One country only: `markets.of(request)` (M1).
- Team page: `/o/<org>/manage/causes/` (owners and admins) picks up to five causes from `apps/events/data/causes.json`; a nonprofit also matches a cause through its upcoming days.
- Days and Perks (N2): `kinds.py` reads the venue pin of upcoming days and the shop pin of live pledges (no new table); an empty list shows the three closest nonprofits and a waiting-list link.
- Tables: `OrgPlace` (a nonprofit's city point, two decimals, kept by a save signal from `data/places.json`) and `OrgCause`. Nothing about a visitor is stored.
- Browser position: `static/nearme/near.js` reorders the cards on the page; it is never sent, stored or logged.
- Notes for the next slice: `NOTES.md`. Tests: `tests/`.
- Find page (FD1): `find/` is a subpackage (filters, database query, counts, cards and reasons, zero-results offers, saved searches, digest, month view); `/near-me/` now redirects to `/find/` (301). Model `SavedSearch`. Numbers and switches: `data/find.json`. Notes: `apps/events/NOTES.md` ("FD1").
