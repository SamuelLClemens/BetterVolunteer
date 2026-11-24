# apps/audience notes: what earlier slices left for the next one

Open this file when a slice changes who sees what, and add the notes for a new slice here. Contract and recipes: `README.md`.

## Shipped
- PV1a (the rules layer of PV1, `docs/MASTER-PLAN.md` section 19): the app, the four audiences, connections and named lists, `services.can_see`, profile sections in `apps/profiles/sections.py` (`profiles/0004_sections`), C10's private or public read as every section's audience, and a test for each audience and each viewer.

- PV1b (the pages of PV1, in the B7a look): Connections at `/connections/` (in the account menu) with Accept, Decline, Withdraw and Remove, Ask to connect on a profile page and on People you may have met, named lists at `/connections/lists/`, and in `apps/profiles` the edit pencil with an audience chip on every part, Settings > Privacy and the first-run suggested setup. A request makes one notice a day naming nobody (`connection_asked`, `apps/notify/connectkinds.py`, email on unless turned off), never for a request kept as declined behind a block. Pages: `views.py`, `listviews.py`, `pages.py` (who is named), templates `audience/`.

## Owner decisions (2026-11-24, asked at the start of PV1b)
- Messaging by handle follows the rule: `apps/messaging/services.recipient_for` also asks `profiles.can_view`, so a member writes only to a profile they may open; anyone else gets the same 404 as an unknown handle (`tests/test_messaging_rule.py`). Messaging tests now give their members public profiles. A side effect to know: a block ends a connection, so a member blocked by someone whose profile reaches only Connections now gets a 404 on the compose page; the profile page already answered 404 to them, so no new fact is revealed.
- People you may have met keeps showing the name and fruit level to people met who both opted in, whatever the Name and Level parts say (asked twice: "Sections win" was chosen first, then changed once it was shown that private-by-default profiles would leave the list empty). The opt-in text already says so; Settings > Privacy repeats it. The connections pages name a person met the same way (`pages._people`).
- A connection request shows the asker's name to the person asked (the Ask button says so); every other name on the connections pages follows the Name part, or People you may have met.
- Customisation (accent colour, section order and move up or down, a show or hide switch per part, one pinned highlight, a mascot avatar) goes to PV1c.

## Carried
- Carried from PV1b: PV1c builds the customisation above (new stored fields, additive). A notice when a request is accepted is not built. Only profile parts exist as shared items: the journal (JR1) and later items add their rows to Settings > Privacy (`apps/profiles/templates/profiles/privacy.html`) and their chip with `profiles/_chip.html`.
- Migration by reading, not rewriting: C10's `Profile.visibility` (private or public) is untouched and is the audience of every section without a `ProfileSection` row of its own; both migrations only create tables (`audience/0001_initial`, `profiles/0004_sections`). PV1b adds no migration: the first-run step and every chip write `ProfileSection` rows, and `needs_setup` is simply "no row yet". `/profile/visibility/` (C10's form, no longer drawn) now also writes a row for every part.
- The silent block is the one in `apps.messaging` (`signals.py` ends the connection when a `Block` row is created; `can_see` also checks blocks, so a row written without signals still closes everything).
- Minors: `apps.quests.minors.is_minor` is False for everyone (no age is stored, accounts are 18 and over until legal item 86). The age band, the teen test person (`apps/sandbox/registry.py` PENDING_PEOPLE) and its sandbox lines wait for the slice that stores an age; `can_see`, `check`, the chips (no Public radio) and the first-run "keep" (a minor's Public is kept as Connections) already clamp a minor; tests monkeypatch `is_minor`.
- Numbers in `data/audience.json` are DRAFT: 20 requests a day, a 30-day wait after an ending, 20 lists, 500 people per list.
