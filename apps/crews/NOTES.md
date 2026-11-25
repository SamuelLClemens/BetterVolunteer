# Notes: crews and bring a buddy (SO1)

Built 2026-11-25 by a build session (Sonnet, chosen by the owner through AskUserQuestion). Both switches are OFF (`data/crews.json`: `crews_enabled`, `buddy_enabled`; the sandbox forces them ON). Legal items 197 to 203 and owner questions 204 to 207 are in `docs/PLAN.md`; the rows are in `docs/SWITCHES.md`; the owner's walk is "Crews and bring a buddy (SO1)" in `docs/TESTING.md`.

## What it does
- A crew is 2 to 12 people invited by a link (`Crew.invite_token`, replaced by the leader with `rules.replace_link`). Its page answers 404 to everyone who is not in it (`rules.find_for`), and so does every action on it. The leader is the starter while they are in the crew, else the member who joined first (`rules.leader_of`).
- The crew sign-up (`signup.sign_up`): the member who presses joins at once through `events.services.join`; every other active member who is neither signed up nor already holding a place gets a `Hold` (kind crew, state held) for `hold_hours` (24), never past the day's start (`holds.expiry_for`: a day under way holds until it ends). All or nothing against `Event.spots_left`; a held member gets the in-app notice `crew_day_held`. Nobody is signed up without their own tap.
- A member takes the place with one tap (`holds.confirm` calls `events.services.join`, so every rule of joining still applies) or with an ordinary Join (`holds.convert_own` runs inside `join`); `holds.release` gives it back.
- Bring a buddy (`buddy.py`): a member who is signed up holds one place for a friend (`Hold` kind buddy with a token and a sharer; one live share a day, at most 3 at once). `sharing.links` builds the WhatsApp, `sms:` and `mailto:` addresses; the site sends nothing and keeps no contact. `/buddy/<token>/` names nobody, is never cached or indexed and changes nothing on GET; the claim page signs the friend up through `events.services.join` and tells the sharer.
- Crew level (`level.py`): verified `HourEntry` minutes on a crew day by members whose crew hold is "joined", against `level_hours`. A member who leaves keeps what they added; nobody's own hours are shown.

## How a held place counts (the one change to other apps)
- `apps/events/capacity.py` (a mixin of `Event`, which kept `taken_count`): `spots_left` and `is_full` subtract `held_count`. `held_count` is the `held` annotation when a list query carried it, else `holds.live_count` (one query), and 0 with no query while both switches are off.
- A hold counts only while `state == "held"` and `expires_at > now`: a lapse frees the place at once, with no job. `holds.settle(event)` marks the rows, tells the people and offers the places to the waiting list; it runs at the start of `events.services.join` and `volunteers.waiting.wait` (after the day is locked) and in `holds.lapse_due`, which `manage.py lapse_holds` and `notify_openings` (once a switch is on) call. A refused call rolls its own writes back, so the bookkeeping of a lapse can wait for the next job.
- List queries add `held` with `holds.annotate_held` (a Subquery; a second Count would multiply `taken`): `events.services.listed` and `find`, Find's cards and month, the home feed and Pick your first day. Measured in the sandbox with both switches on: twelve more days added no query to `/en/opportunities/`, `/en/find/` or `/en/home/`.
- `Event.has_ended` reads `now` imported by name (`apps/events/models.py`): a test that pins the clock patches `timezone.now` and `apps.events.models.now` together (`tests/conftest.py`, the `clock` fixture, built on `at_midday`).

## Not built, and why
- Days with roles (owner question 207): a role has its own spots, approval and waiting list, so crews and buddies refuse such a day ("This day asks each person to choose a role").
- Any age rule: `apps/quests/minors.py` `is_minor` says nobody is a minor and no slice stores an age band; every entry point asks it first (items 86, 192, 197).
- A cap on how many days one crew may hold at the same time (item 204): each hold lasts 24 hours at most and needs the crew's own members.
- A menu item or home card for `/crews/` (RT1, BZ2 and NP3 added none), a notice to a nonprofit (206), an expiry for old lapsed holds (203), crew quests (GM1), the recap (SO2) and the social (SO3).

## For the next slices
- SO2 (recaps): a crew's days are `CrewDay`; who took a place is `Hold` kind crew, state joined. A recap may read both and `level.standing`, never a member's hours. SO3 ("the recap invites the crew"): `rules.mine` and `/crews/<id>/`.
- PV1c: the crew page is members-only with no other setting (item 199); if `apps/audience` gets a rule for groups, ask the owner before widening it.
- The day page says "Places 1 of 6 places taken" and a separate line gives the held count; changing the row itself means editing `events/detail.html`.

## Traps found
- `at_midday` pins `timezone.now` only. `Event.has_ended` would call a day in October ended against the real clock: patch both.
- `@transaction.atomic` on a function that returns early still opens a savepoint (two queries). `holds.settle` tests the switch first and calls the atomic `_settle` (a test asserts zero queries with both switches off).
- `notices.send(user, kind, key, **facts)` already has a parameter `kind`: a fact called `kind` raises. The lapse notice uses `source`.
- `HourEntry` has one active entry per person and day (`hours_one_entry_per_day_joined`): level tests use one entry each and change its minutes.
- ruff moves a comment after a late import onto the import line and breaks the sort: put the comment on its own line. `apps/events/models.py` hit the 300-line guard, so the capacity properties moved to the mixin.
- A refused `buddy.claim` rolls back the `settle` inside it: the lapse test runs the job (`holds.lapse_due`) and checks the state and the notice afterwards.
- The day page loads `crews.css` only through `{% crew_styles %}` in its head block (nothing while both switches are off); without it the panel drew bare list bullets.
- Styled inputs need a `div.field` around the label and the input; `ul.actions` shows bullets unless its `li` set `list-style: none`.
- `{% blocktranslate with name=x count total=n %}` is the form that counts; `count=n` inside `with` does not.

## Sandbox
- Cleo Crew (a test person) and Priya Patel, Marco Silva and Tess Tran (supporting cast, never sign in) have no hours at all, so no level or benefit moves; the days are at Brooklyn Neighbors Pantry, whose volunteer list no test step lists (`apps/sandbox/seeds/s76_crews.py`). The seed does not import `apps.hours`, `levels`, `quests`, `rewards` or `benefits` (a test reads its source). The Clock job `lapse_holds` (`apps/sandbox/jobs/crews.py`) is the only way to move time: the made-up hold for Marco is already past its time.
- The crew level shows 1 in the sandbox; the unit tests prove it grows (`tests/test_level.py`).

## Numbers
- 118 tests in `apps/crews` and 6 in `apps/sandbox/tests/test_seed_so1.py`. The proofs: `test_signup.py::test_a_crew_of_three_signs_up_together_with_held_places` and `test_lapse.py::test_the_hold_lapses_after_24_hours` (exact boundary on the pinned clock).
- Local PostgreSQL 16.2 (pgserver): crews, the SO1 seed test, events, volunteers, home, nearme and notify, 697 passed and 1 skipped in 68 s. The whole suite on SQLite: 4,869 passed, 9 skipped, 0 failed in 378 s (run 2026-11-26, the day after the clock fix of NP3 was on `origin/main`).
