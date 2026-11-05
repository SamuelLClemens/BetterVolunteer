# apps/checkin notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- C7 (location check-in and check-out, rotating QR code, auto-verification and risk flags in `apps/checkin`, PR 18)
- H4 (location evidence and consent: `apps/checkin` `consent.py`, `readings.py`, `watch.py`, `recover.py`, `policy.py`, `data/checkin.json` DRAFT, `hours.automatic.verify`, `/privacy/`; additive `checkin/0002` and `hours/0007`; PR 68, merged 2026-11-03 03:40 UTC, 67599ce, deploy then live smoke 8/8)

## Carried
- Carried from H4 (`apps/checkin` README, `data/checkin.json` DRAFT: 10 minutes between readings, 10 minutes recover margin, 0 outside readings allowed; founder to confirm): consent first (`checkin:consent`, `/opportunities/<id>/location/`, add-only `LocationConsent` with `consent.TEXT_VERSION` "1"); without agreement every position is dropped unread, check-in still works, is flagged `no_position` and the hours go to the team; no in-app way to take the agreement back (legal item 33). While checked in with the day's page (or the home Now card) open and on screen `checkin.js` posts a reading to `checkin:reading` every 10 minutes (no timer while hidden, nothing kept in the browser; the server compares and drops it); kept: counts inside, outside and unusable and `last_inside_at`; a reading outside beyond the allowance adds `left_venue`, a faster stream is ignored. `recover.evidence`: a clean check-in vouches from check-in to check-out inside the day's window; a hand-logged entry with clock times inside it verifies by `checkin_window`; a missed check-out is offered the last inside reading (day panel and Log hours `?day=`, quarter hours) and verifies by `recovered_checkout` within 10 minutes of it, else the team decides, and logging closes the open check-in. `hours.clock.check_window` now also refuses time covered by a pre-H2 check-in entry; the home query budget test is 16 (consent lookup). Founder may want extra time outside the posted window to verify too. New legal item 33 (21 stays open); strings stay English outside T1.

## See also
- `apps/hours/NOTES.md`: C6 and C7 (the limits for hours and for check-in), H2 (a check-in entry stores its window) and H3.
