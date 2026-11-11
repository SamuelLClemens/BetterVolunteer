# nearme: find nonprofits by cause and distance (N1)

- Page: `/near-me/` (`nearme:search`), a plain GET form (cause, a typed US ZIP or city / Israeli city, distance); a 404 while `enabled` is false in `data/nearme.json`. One country only: `markets.of(request)` (M1).
- Team page: `/o/<org>/manage/causes/` (owners and admins) picks up to five causes from `apps/events/data/causes.json`; a nonprofit also matches a cause through its upcoming days.
- Tables: `OrgPlace` (a nonprofit's city point, two decimals, kept by a save signal from `data/places.json`) and `OrgCause`. Nothing about a visitor is stored.
- Browser position: `static/nearme/near.js` reorders the cards on the page; it is never sent, stored or logged.
- Notes for the next slice: `NOTES.md`. Tests: `tests/`.
