# apps/audience notes: what earlier slices left for the next one

Open this file when a slice changes who sees what, and add the notes for a new slice here. Contract and recipes: `README.md`.

## Shipped
- PV1a (the rules layer of PV1, `docs/MASTER-PLAN.md` section 19): the app, the four audiences, connections and named lists, `services.can_see`, profile sections in `apps/profiles/sections.py` (`profiles/0004_sections`), C10's private or public read as every section's audience, and a test for each audience and each viewer.

## Carried
- Carried from PV1a: no page asks, accepts, declines or removes a connection or manages a list yet, and no member can choose Connections or Chosen connections (the form on `/profile/` keeps Only me and Anyone with the link). PV1b builds them in the B7a look: the edit pencil, the audience chip on each section, Settings > Privacy, the first-run suggested setup (name, photo and level for Connections), people met as suggestions, and the message a member reads for each refusal (`connections.RuleError` carries it). Until then the rules run only through tests and the sandbox seed (`apps/sandbox/seeds/s50_audience.py`).
- Migration by reading, not rewriting: C10's `Profile.visibility` (private or public) is untouched and is the audience of every section without a `ProfileSection` row of its own; both migrations only create tables (`audience/0001_initial`, `profiles/0004_sections`), so the owner's Data safety rule (`docs/OPS.md`) needs no exception and the release before PV1a keeps working on the same database. A first version widened the column and rewrote "private" as "only_me"; `scripts/check.py` refused it without a production backup and restore check, so it was replaced before any commit.
- The silent block is the one in `apps.messaging` (`signals.py` ends the connection when a `Block` row is created; `can_see` also checks blocks, so a row written without signals still closes everything).
- Minors: `apps.quests.minors.is_minor` is False for everyone (no age is stored, accounts are 18 and over until legal item 86). The age band, the teen test person (`apps/sandbox/registry.py` PENDING_PEOPLE) and its sandbox lines wait for the slice that stores an age; `can_see` and `check` already clamp a minor to Connections.
- People you may have met (C12) still shows a name and a fruit level to people met who both opted in, whatever the Name and Level sections say; only its profile link follows the rule. Whether the opt-in should give way to the section audiences is the owner's call (PV1b).
- Numbers in `data/audience.json` are DRAFT: 20 requests a day, a 30-day wait after an ending, 20 lists, 500 people per list.
