# apps/sponsors notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- sponsorship plans and plan choice (`feat/plans-page`)

## Notes
- Sponsorship plans (D1 first part): `/plans/` (`pages:plans`) and `sponsors:choose` in `apps/sponsors`, `data/plans.json` (DRAFT, every price null, money wording is legal item 12); only the owner of a pending or approved business chooses (admins and staff read), each change adds a `SponsorshipChange` line, `plan_for(org)` returns a dict that also reads as attributes, colour tokens `--plan-*`; the site has no Open Graph tags yet, so none were added; not built: payment, `sponsors:plan` (post quota, Amplified by), logo rotation; strings are machine-translated into he only (T2 reviews). Owner decisions of 2026-10-25 are in docs/PLAN.md; the card check at `/v/` now shows the level only and the plans page says no business has joined yet (`launch_notice`). The landing page follows.

## See also
- `apps/orgs/NOTES.md`: the owner mock-ups (the plan box on the dashboard).
