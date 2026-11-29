# Notes: recaps, kudos, day chat, follows and the calm list (SO2)

Built 2026-11-29 by a build session (Sonnet, chosen by the owner through AskUserQuestion; the owner also answered two questions in the session: no age band in this slice, and the chat window). All six switches are OFF (`data/belonging.json`: `recaps_enabled`, `kudos_enabled`, `chat_enabled`, `follows_enabled`, `going_enabled`, `calm_enabled`, and `minors_enabled`; the sandbox forces the six ON). Legal items 208 to 217 and owner questions 218 to 222 are in `docs/PLAN.md`; the rows are in `docs/SWITCHES.md`; the owner's walk is "Recaps, kudos, day chat, following and the calm list (SO2)" in `docs/TESTING.md`.

## What it does
- Recap: a `post_save` receiver on `CheckIn` (`signals.py`) calls `recaps.make` when a check-out is saved, so the recap exists at check-out and always inside the 2 hours of the plan. It is made only for outcomes verified or review (not "no hours"), only when the check-out is saved within `recap_window_minutes` (120) of the time it happened (a recovered check-out from long ago, and every seeded check-out, make none), once for a person and a day, and the member gets the in-app notice `recap_ready`. Only its member opens `/recaps/<day>/` (everyone else, a minor and a switch that is off meet a 404). The page is read when it opens, so it fills in as others check out and hours are verified.
- The number a team reports (`DayOutcome`, `outcomes.py`, `teamviews.py`): one number and a label of at most 60 words-only characters per finished day, by owners, admins and coordinators (`events.may_run_days`, not `orgs.may_edit`, which is only owner and admin). Always worded "The team at X reports: ..." (item 211).
- Kudos (`kudos.py`, `people.py`): a fixed list (`kudos_kinds`), one for a pair and a day, only between people met on that day by the rule of People you may have met (`meet.met_ids_on`, new in `apps/social/meet.py`), neither blocked, both adults. The receiver sees the kind and never the giver. Every refusal that could tell something about a stranger says the same words.
- Day chat (`chat.py`, `chatviews.py`): the people with a `SignUp` only; posting opens 48 hours before the start and stops when the day ends, readable 72 hours after, then closed (owner, 2026-11-29: `window()` is one function and each boundary is tested one second on each side). One line, 500 characters, no web address, 20 an hour. Report (five reasons, `ChatReport`), a silent `apps.messaging.Block` (it also ends a connection), staff hide in the admin (`moderation.py`: hide the message, or the author's sending everywhere through `apps.messaging.hiding`). A member never reads a blocked author, a member whose sending staff hid, a hidden message (the author still sees their own) or the other age class. `manage.py purge_chat` deletes messages 30 days after the chat closes; `notify_openings` runs it while chat is on and prints a line only when it deleted something, so the Clock output is unchanged.
- Follows and going (`follows.py`): `OrgFollow` is private (the nonprofit sees nothing). "Going" is each member's own off-by-default choice; a count (never names) of connections going to a day shows only when both chose it (`audience.services.relations` drops blocked pairs).
- The calm list (`calm.py`, `/calm/`): own recaps, connections' recaps shared with Connections (through `audience.services.can_see`), the numbers followed nonprofits report and their new days, newest first, the member's market only (M1), 14 days, at most 60 items; the last element is always "You are caught up" (a test for empty, one, many and the cap).
- Every part asks `access.py`: the switch first (so an off part costs no query), a signed-in member, and `minors.is_minor` called through the module (tests monkeypatch `apps.quests.minors.is_minor`; `from ... import is_minor` would bind too early). `minors_enabled` (OFF) is the one switch that lets a minor in; then a minor and an adult never see each other's messages, names, kudos, recaps or going counts. No age is stored.

## Not built, and why
- Photos in a recap, shared memories (JR1), the share card as a picture (share addresses only), the after-good social that invites the crew (SO3), nonprofit text posts (owner question 221), a kudos count on the profile (219 (c): it needs a PV1 profile part), names in the going count (216 (b)), a menu item, home card or bottom-bar entry (220: reach a recap from its notice or the day page, `/calm/` and `/following/` by address and from Settings > Privacy), a recap for a recovered check-out, a staff queue page for chat reports (the admin only, item 213 (c)), and any age band (items 86 (a), 192, 197, 208).

## For the next slices
- JR1: add shared memories to `calm.py` as one more source that builds `Entry` rows and passes `audience.services.can_see`; put the journal's row in Settings > Privacy beside `{% privacy_row %}`; a recap may link to a memory from `recappage.context`.
- SO3: "the recap invites the crew": `recappage.context` and `apps/crews` (`rules.mine`).
- The age band: change only `apps/quests/minors.py`; then decide item 208 and set `minors_enabled`.
- IM1: `DayOutcome` is the one reported number for a day.

## Traps found
- `recaps.make` reads the real clock (`timezone.now()`), so a test pins it with the `clock` fixture of `apps/crews/tests/conftest.py` (imported with `at_midday`) and passes the same time to `check_out`. A check-out saved more than 2 hours after it happened makes no recap: this also stopped the sandbox seed's check-outs from making recaps and notices.
- The people met on a day need a verified hour of the viewer on that day, so a recap right after a check-out without hours verified shows nobody yet.
- Admin tests: pytest-django's `admin_client` is sent to login here; sign a staff user in as `apps/benefits/tests/test_admin.py` does (`is_staff`, `is_superuser`, `force_login`).
- Pages escape apostrophes (`&#x27;`): do not assert on a day title that holds one.
- The strings of `apps/notify/belongingkinds.py` belong to the `notify` catalogue: run `i18n.py extract notify` as well as `belonging`, or `test_i18n_template_calls` fails.
- An inclusion tag used by a partial must return every name the partial reads (`follow_button` first returned `follow_org` only: `NoReverseMatch` with an empty slug).
- A boolean in a new `data/*.json` must be in `data/sandbox/overrides.json`, forced ON or excluded with a reason (`minors_enabled`, `chat_links_allowed`).
- `HourEntry` has one active entry per person and day, so the seeded finished day is 30 hours back: Remy's live check-out today is on another calendar day.
- The brief's first-run clock: today (a Sunday near a month's end) one existing test failed on a clean `origin/main` (`test_calendar.py::test_today_is_marked_once_and_the_current_month_is_the_default`), not related to SO2.

## Sandbox
- Remy Recap (a test person, Brooklyn) and Ines Ortiz and Omar Haddad (supporting cast) have 3 verified hours each on "Evening coat sort" at Brooklyn Neighbors Pantry, which ended 27 hours before the Reset; "Pantry open house" runs from 1 hour before to 11 hours after the Reset (`apps/sandbox/seeds/s78_belonging.py`). Nobody who existed before got an hour, and a test proves the Clock's "released 4, held 6" and the ledger replay are unchanged.
- Remy can check in without location and out again on the running day to meet a recap and its notice.

## Numbers
- Tests are in `apps/belonging/tests` and `apps/sandbox/tests/test_seed_so2.py`; the proofs of the plan's done-when line are `test_recap.py::test_a_recap_appears_within_two_hours_of_check_out`, `test_chat_window.py` (every boundary), `test_chat_rules.py` (a minor never sees an adult's message, both directions) and `test_calm.py` (the list ends with "You are caught up").
- Baseline on a clean `origin/main` today: 4,868 passed, 1 failed (the calendar date trap), 9 skipped in 748 s.
