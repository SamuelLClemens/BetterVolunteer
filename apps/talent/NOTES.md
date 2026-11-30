# Slice TL1 notes: talent search for businesses and nonprofits

## What was built
- A separate app with three tables: `Openness` (one row per member), `Contact` (messages and invitations) and `OrgDay` (a business's count for one UTC day).
- Two opt-ins, one per side: "Open to work" (businesses) and "Open to nonprofit invitations" (nonprofits). A search starts from the opt-in table and reads only rows with that side's flag on, in the searcher's country, with an active account, never the searcher.
- Searchers: the owner or an admin of an approved business (employer side); the owner, an admin or a coordinator of an approved nonprofit (nonprofit side). The page answers 404 for anyone else, for another market and while the side's switch is off. The switch is checked in the service as well as the view.
- A result is built only from G11's `record.build(user, parts chosen for this side)`. Every filter matches that same record, so a part the member does not show can never match (hours, skills, causes). Declared skills (`MemberSkill`) reach nonprofits only. Area and name show only when the member turned them on.
- Each member is shown by an opaque reference (`secrets.token_urlsafe(16)`), never an id or handle. The reference changes when a flag turns off, so an old search page cannot reach them.

## Rules the tests hold
- A member who has not opted in, a minor, a closed or hidden account and a member of another country are never found and never reached. A minor cannot turn a flag on.
- No rating, red flag or reliability number reaches a searcher: sentinel words planted in `VolunteerRecord` and `CoordinatorRating` never appear in the page, the result objects or the member's export, and no file of the app imports the ratings tables.
- No download: the app has four routes, every page answers `text/html` with `noindex` and no cache, and no link or form names a file format.
- A business's day counts every attempt, a blocked one included; a member receives `invitations_per_week` delivered invitations in seven days at most; a blocked or hidden sender is told "Sent." and nothing arrives.
- A mutation check (nine safety rules broken one at a time) fails the tests each time.

## Switches (`data/talent.json`, DRAFT)
- `employer_search_enabled` and `nonprofit_search_enabled` OFF; both ON in the sandbox (`data/sandbox/overrides.json`).
- DRAFT numbers: `employer_messages_per_day` 10, `invitations_per_week` 3, `results_per_page` 20, `scan_limit` 500. A number that is not a whole number of at least 1 falls back to the default.
- Questions: items 147 and 148 (wording unchanged), new items 430 to 439 in docs/PLAN.md.

## Choices and limits
- A search builds the record of up to `scan_limit` members (newest choice first) and stops once it has one page plus one; a member beyond that limit is not found (item 433).
- No email or notice is sent for a message or an invitation; they wait on `/talent/` (item 434). `apps.messaging.notices` points to the messaging inbox, so it is not reused.
- A block is per person (messaging's `Block`); there is no block for a whole organization (item 436).
- Certificates are slice PS1 and are not built, so no result shows one (item 438).
- No menu item or entry link yet; the pages are OFF. `is_minor` is False for everyone today, so the minor rules are tested with a patch.
- Sandbox: Sam Seasoned is open to both sides (`apps/sandbox/seeds/s82_talent.py`, no hours added); Maya Park is not.
- "Reliable" is a skill name (`apps.events.skills`), so an endorsed or declared skill may read "Reliable · 1" on a card. It is the member's endorsement, not RT1's reliability number, which never reaches this app (`tests/test_leaks.py` endorses it and sweeps the whole results section; item 439 asks the owner whether it may show).
- Result lists use `talent-chips` with the shared `.chip` part. `.chips` is styled only in `events.css`, so G11's `_record.html` lists show as plain bullets on the record page (a follow-up for G11, not changed here).
- Measured 2026-11-30 on the sandbox (switches ON): `/en/` and `/he/` search and member pages at 375 px, no sideways scroll; `scripts/budget.py` LCP 1348 to 1592 ms, CLS 0, page JS 0 KB.

## Tests
- `uv run pytest apps/talent` (search, leaks, contact, pages) and `apps/sandbox/tests/test_seed_tl1.py`.
