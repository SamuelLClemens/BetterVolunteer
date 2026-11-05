# apps/waitlist notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Carried
- Carried from L1 (`apps/waitlist`, README; `data/waitlist.json` DRAFT: founder to confirm; legal item 39 in `docs/PLAN.md`; additive `waitlist/0001`, one table `Entry`): `/waitlist/` (`waitlist:join`) with confirm, remove and thanks pages, the offer on `/join/`, the landing, nonprofit, business and invite pages; every address gets the same answer; one double opt-in email counted in E4's `EmailDay` against a ceiling of 30 (the list never takes the day past it; over it a row waits and `services.send_pending`, the admin action or `manage.py waitlist_daily` sends it: the go-live session schedules the command); unconfirmed entries purge after 30 days; admin filters, counts and Invite selected (confirmed addresses join `Invitation`); rate limits use Django's cache (the shared `bv_cache` table of L2); Hebrew strings are machine drafts for L5b; not built: a resend for a lost email (remove and join again), a scheduled job, the public count's wording review.

## See also
- `apps/notify/NOTES.md`: E4 (`EmailDay`, the day's email ceiling that the double opt-in email counts against).
