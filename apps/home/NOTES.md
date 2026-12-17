# apps/home notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- member home (PR 26)
- L3: the feed collapses repeated entries (the pull request number is in `docs/HANDOFF.md`)

## Carried
- Carried from member home (PR 26; owner asked for the Member mock-up, 2026-10-24): `/home/` has three columns from 1100 px and one on phones, a welcome card for a new member, Now and Next with check-in a tap away (the day's check-in panel, so the position is read on the tap), a feed of real records only, and a small calendar. Waiting on other slices: Post box and business bubbles (E2), invite and people met (built in C12), Rewards button (shown since the rewards page), "nearby" days (no home area stored), the mock-up's Location, Start and End on Log hours (`hours` holds nonprofit, date and length), and a real filter on `hours:mine` (the two links jump to its sections). Strings stay English outside T1.

- Carried from L3: `feed.collapse_hours` makes one "member" bubble of each run of verified entries with the same nonprofit (time added up, `entries` counted, the latest decision date; the whole history is read, not a window) and `feed.collapse_days` one "nonprofit" bubble per nonprofit for its first open day with `more` other days counted; `open_days` now returns up to six non-full days and `build` keeps three bubbles. The "Sharing with your community is coming soon" card is gone (the Post box returns with E2). The query count is unchanged.

## See also
- `apps/hours/NOTES.md`: H1 (member home's compact log form posts `org=<id>`).
- `apps/orgs/NOTES.md`: the owner mock-ups and the dashboards.
- `apps/levels/NOTES.md`: G2 ("N h to Active" on home).

## L9
- Carried from L9: `/home/first-day/` (`home:first_day`, `firstday.days_for`) is where `accounts.services.after_join_url` sends a new member: up to 3 open days with room in `User.country` (else the visitor's market), days in `User.city` first, each a link to the day; with none, the promise to be told (notice and email, `notify:preferences`). `events/openings.py` and `manage.py notify_openings` make the `days_open` notice (`notify/daykinds.py`, once per place per member, members who joined in the last 90 days with no day joined): the go-live session schedules the command daily. Strings are in English; Hebrew is filled for this page.

## BV-NEXT1
- One filled button that fits the person, decided once in `services.next_step` (kinds `find`, `open`, `panel`): a day to check in to or out of now leaves it to the check-in panel; otherwise the next day joined, opened from the header; otherwise "Find a volunteer day". A new button on this page is `btn-outline`, or it goes through `next_step` (`tests/test_next_step.py` counts the filled ones).
- The Now card is drawn only with a day today, the Next card only with a later day; with neither, one card says so, and a new member sees the welcome card alone. `joined_days` keeps a day with an open check-in until `checkin.LATE` after its end, so Check out stays at hand. `{% checkin_panel event state=... %}` takes the state already worked out. Nothing is stored in the browser.
