# apps/ratings notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- reviews, coordinator ratings and endorsements (C8: `apps/ratings`, `data/ratings.json`)

## Carried
- Carried from C8 (`apps/ratings`; README): reviews at `/o/<org>/reviews/` and `/o/<org>/review/` need verified hours, are one each, never from the nonprofit's own team, show a first name and a Verified volunteer mark, get one public reply (owners, admins), can be reported by signed-in people and hidden by staff in the admin, and sit on the nonprofit's page. Coordinator ratings (approve or not, a note; only for coordinators who verified your hours) are private to the coordinator and owners and admins, never shown with a name, and public only as an approval share from 5 ratings (`data/ratings.json`, DRAFT; founder's choice 2026-10-27). Endorsements are written by owners, admins and coordinators at `/o/<org>/manage/volunteers/` and shown on `/u/<handle>/` only after the volunteer accepts at `/feedback/` (a change asks again; accepting a stale version is refused; a declined one cannot be re-sent); a profile names the endorser's first name and role, never the nonprofit (legal item 16). Not built: peer endorsements, the Reviewer badge and a reviews tile (the vision says reviews are never rewarded: founder decides), notices (E4), reviews of unclaimed pages (G1); strings stay English outside T1.
