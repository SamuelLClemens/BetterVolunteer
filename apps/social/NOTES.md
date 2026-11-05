# apps/social notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- C12 (people you may have met, follow, invite a friend: `apps/social`, additive migration `social/0001`; PR 60)

## Carried
- Carried from C12 (`apps/social`; README; `data/social.json` DRAFT; tables `Preference`, `Follow`, `Hidden`, `Referral`): `/people/` has one opt-in switch, off by default; two members see each other only when both opted in and both had hours verified on the same volunteer day, as a name and fruit level (a profile link only if public), never an email, nonprofit, date or place; every refusal is the same 404; off hides and deletes nothing; follow is one way and the followed sees a count; Not now hides both ways and can be undone; the invite is the page link, `wa.me` and `sms:` (no contact upload, no name in the text), `/invite/<code>/` is the same page for every code, and a friend who joins in that browser counts for the inviter (a number) and earns the Connector badge; while `BV_INVITE_ONLY` is on the link does not bypass the pilot list (founder: should it?); new legal item 29; not built: email invites, Web Share, notices (E4), a feed of followed people (E2); strings stay English outside T1.
