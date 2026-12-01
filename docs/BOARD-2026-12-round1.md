# Design and user-experience board, round 1 (2026-12-01)

First round of the standing board from `docs/FINISH-PLAN.md` Wave 3. Four seats (Sonnet subagents, read-only) reviewed the sandbox: user experience and accessibility (U), visual design (D), volunteer engagement (E), nonprofit and business content (SN). The main session (Opus) reran the evidence for every finding that became a slice or was rated High, merged duplicates, applied one severity scale and wrote this file.

## Commits and method

- Screens and HTML reads: commit `8eafe67e`, sandbox on port 8791 (`scripts/sandbox.sh`), seven test people plus signed-out visitors in both markets.
- This file sits on `origin/main` `4a88172d`. Packages A (separation) and C (speed) merged after the screens. Their diffs touch `apps/hours/forms.py` (country filter) and `apps/nearme/static/find/find.css` (off-screen cards); neither fixes a finding below (checked with `git diff 8eafe67e origin/main`).
- Screens: `scripts/shot.py` at 375 and 1280 px, light and dark, full page plus first screen. Runs: visitor-us (8 pages), visitor-il (5), nora (new volunteer, 3), finn (fresh volunteer, 2), sam (seasoned volunteer, 5), cora (US coordinator, 3), bea (business owner, 2), dana (Israeli volunteer, 3), yael (Israeli coordinator, 2). 264 PNG files (33 pages, 4 variants, full page and first screen). They live in the session scratchpad and are not committed. To regenerate one run: `uv run python scripts/shot.py --base http://localhost:8791 --widths 375,1280 --themes light,dark --out OUT --cookie bv_market=US --cookie sessionid=<id of PERSON> /en/home/`.
- Measures: a headless Chrome script computed contrast (nearest opaque background), tap-target sizes, text under 12 px, headings, alt text and sideways scroll for each page, width and theme.
- Severity: High blocks a task or fails WCAG 2.2 AA on primary content; Medium slows or confuses; Low is polish. The main session re-rated every seat finding on this scale.
- Session ids never appear here: commands use `<id of PERSON>`.

### Coverage limits

- The machine ran at a load average of 450 to 650. Chrome had to run one copy at a time with a 300 s socket timeout. Signed-in measures were complete only for nora while the seats worked, so the seats worked from HTML and PNGs for the other people. The main session checked the late measures afterwards: finn, cora, bea and yael are complete and show 0 contrast failures, 0 sideways scroll and one h1 on every page. Sam's measure run failed (empty file), so sam has no contrast or target figures. Seven of dana's 12 readings are browser error pages and are discarded; only `/he/hours/new/` (1280 px, dark) and `/he/quests/` are valid.
- Dana's screens arrived after the seats finished. The main session reviewed two of her folds (`/he/home/` and `/he/hours/new/` at 375 px); no seat reviewed them.
- No sandbox person has hours waiting for verification from the volunteer side (finn shows 0 h verified and 0 h waiting), so pending-hours states on volunteer pages are untested.

## Fix slices (new work)

Each slice lists its model, the findings it closes, its files and its done criterion. Slices touch separate files and may run in parallel, except where "stack after" is stated. None needs a new legal item. New Hebrew strings follow T1 and the native review (legal item 44).

### BR1. Form help and errors reach screen readers (High)
- Model: Sonnet. Findings: U1, U7.
- Problem: the shared field partial renders help text and errors with no `id`, while Django emits `aria-describedby="id_start_helptext"` and so on. On `/en/hours/new/?org=riverside-garden-collective` all 3 `aria-describedby` references point at nothing (0 matching ids). The help text carries the rule that an end at or before the start counts as the next day. The same partial is used by 36 templates. Separately, the Date field on that page is empty and required, while the home accordion prefills today.
- Files: `apps/accounts/templates/accounts/_fields.html`, `apps/hours/forms.py`, one test.
- Done when: on `/en/hours/new/?org=riverside-garden-collective` and `/he/hours/new/?org=nonprofit` every `aria-describedby` id resolves to an element; a field with an error carries `aria-invalid="true"` and an `aria-describedby` that includes its error list id; the Date field defaults to today; a test renders the hours form and asserts zero dangling idrefs.
- Reproduce: `curl -s -b "sessionid=<id of new>; bv_market=US" 'http://localhost:8791/en/hours/new/?org=riverside-garden-collective' | grep -o 'aria-describedby="[^"]*"'`, then grep for `id="id_start_helptext"` (no hit).

### BR2. Find tabs and filters at 375 px (Medium)
- Model: Sonnet. Findings: U4, U3.
- Problem: the tab row "Opportunities, Nonprofits, Perks, Jobs" is a flex row without wrap (`.tabs` in `apps/events/static/events/calendar.css:64`, loaded by Find). At 375 px "Jobs" starts at about x 360 and is clipped, with no scroll cue (`nora/en-find-375-light-fold.png`). The filter checkboxes are 13 by 13 px inside 25 px label rows: AA passes because the label is the target, but every row is under the 44 px goal (28 targets per page variant on `/en/find/` and `/he/find/`).
- Files: `apps/nearme/static/find/find.css` (scope the change to `.find-tabs` so the calendar tabs do not move).
- Done when: at 375 px all four tabs are fully visible (wrapped) or sit in a scroll region with a visible cue, in English and Hebrew; filter label rows are at least 44 px high and the boxes at least 20 px; the measure script reports 0 targets under 44 px for the Find filters.

### BR3. First steps end for established volunteers (Medium)
- Model: Sonnet. Findings: E1, E4, E11, part of E2.
- Problem: sam, with 1,280 verified hours, sees "First steps: 3 of 5 done" on home, quests and profile, because the check-in step counts only `source` in `("location", "qr")` (`apps/quests/steps.py:22`). Dana (12 verified hours) sees "2 of 5 done". Four different steps share the button label "Do this step", and the check-in step links to home. A new volunteer's first badge goal asks for 4 weeks in a row. Sam's profile shows "0 Causes" beside 160 days volunteered.
- Files: `apps/quests/steps.py`, the quest step and home quest card templates, the profile contributions template, `locale/he`.
- Done when: sam's `/en/home/`, `/en/quests/` and `/en/profile/` show no First steps card; nora's still does; each step button names its step; the check-in step links to the person's next joined day, or to Find when there is none; the profile label reads "Causes stamped" and links to the passport; a test covers a volunteer with verified hand-logged hours.

### BR4. Verify page layout (Medium; stack after package B)
- Model: Sonnet. Findings: D1, D10, the fold fact of D5.
- Problem: "Hours report for a funder" sits outside the page container: x 0 at 375 px in English, right edge at x 375 in Hebrew, against a 16 px gutter for every card (`apps/hours/templates/hours/queue.html:12`). Section headings ("Waiting", "ממתין") are centred over start-aligned cards. At 375 by 812 the first card's Verify button is half under the bottom bar (button about y 715 to 765, bar from y 748).
- Files: `apps/hours/templates/hours/queue.html`, `apps/hours/static/hours/hours.css`. Package B edits the verify list ("Show more"), so build this on top of B.
- Done when: at 375 px the funder link starts at least 16 px from the inline start in English and Hebrew; section headings align to the start; the first card's Verify button is fully above the bottom bar at 375 by 812.

### BR5. Tap targets and one wrong selector (Low)
- Model: Haiku. Findings: D4, U2, U8, U9.
- Problem: `static/css/parts.css:74-76` reads `[dir="rtl"] .thermo, .progress { --wipe-dir: to left }`, so every `.progress` bar wipes right to left in English. Stand-alone links in `<p class="aside">` (67 uses) and contact rows are 20 px high; the 24 px spacing exception keeps them within AA, but they are under the 44 px goal. The 12 Account menu links and the skip link are 41 px. Mini-calendar day links on home are 36 by 36 px. The late measures add one case: on dana's `/he/quests/` the stand-alone link "צפייה במה שפתחתם" is 141 by 20 px. They also count finn's Log hours accordion labels (Nonprofit, Date, Start) as 22 px targets; the inputs, not the labels, are the targets there, so that is outside this slice.
- Files: `static/css/parts.css`, `static/css/forms.css` (`.aside a` only), the account menu CSS, `apps/home/static/home/home.css`.
- Done when: the selector reads `[dir="rtl"] .thermo, [dir="rtl"] .progress`; the measure script on nora's `/en/home/` and `/en/hours/new/` and dana's `/he/quests/` reports no stand-alone link, account menu item or mini-calendar link under 44 px.

### BR6. Hebrew counts and one unit for a run (Medium)
- Model: Sonnet. Findings: E7.
- Problem: the same person's run is "47 weeks in a row" on the profile badge and "11 months in a row" on quests (sam); dana sees "4 שבועות ברצף" and "1 חודש ברציפות". Counts use one noun form: "1 עמותות", "0 תחומי פעילות".
- Files: the badge, profile and quests templates, `locale/he`.
- Done when: profile and quests name the run in the same unit (or label the two as different measures) in English and Hebrew; count strings use `ngettext` with Hebrew singular and plural; the new strings are listed for T1.

### BR7. Colour and radius tokens (Low)
- Model: Haiku. Findings: D11.
- Problem: about 20 level colours (`apps/levels/static/levels/levels.css:6-25`), the accent palette (`apps/profiles/static/profiles/accents.css:3-34`) and two values in `apps/events/static/events/nearby.css` (lines 163 and 190) bypass `static/css/tokens.css`; about 45 values repeat `border-radius: 999px`.
- Files: `static/css/tokens.css`, `levels.css`, `accents.css`, `nearby.css`.
- Done when: `--radius-pill` exists and is used; the level and accent colours are light and dark pairs in `tokens.css`; a grep for hex colours outside `tokens.css` finds only the print card and the mask in `parts.css`.

### BR8. Home community rows and business dashboard (Low; stack after package B)
- Model: Sonnet. Findings: D7, D12, SN9, the wording part of SN8.
- Problem: "Your community" rows squeeze each nonprofit name into a column about 60 to 75 px wide, three lines per name (`nora/en-home-1280-light.png`). Bea's dashboard stacks three full-width buttons of equal weight under the plan card. Bea's public page shows the "Supporter" tier while her dashboard says "No plan yet" twice; these are two different things (the tier comes from neighbours using the discount, seeded in `apps/sandbox/seeds/s66_bizpage.py`; the plan is a paid sponsorship), and neither page says so. The perk line "Every Active volunteer gets 5% off" does not link to the levels page.
- Files: `apps/social/static/social/social.css` (package B edits the invite card in this file), `apps/orgs/static/orgs/dash.css`, the business dashboard and business page templates, `locale/he`.
- Done when: community names sit on their own line beside the avatar at 375 and 1280 px; the dashboard has one filled button; the dashboard explains tier and plan in one line each; "Active" links to `/en/levels/`.

## Already planned or in a package (no new slice)

| Finding | Measured fact | Where it goes |
|---|---|---|
| D2 invite card | At 1280 px the card is about 100 px wide and about 780 px tall, taller than the profile card above it. Dana's Hebrew home shows the same one-word column at 375 px. | Package B. Its fix must cover 1280 px, not only 375 px. |
| D5 verify list | First screen shows no whole card action at 375 px. | Package B (verify list), with BR4. |
| E5 doubled level | `חבר ברמת רמת תפוח` on dana's home and profile; the masculine "חבר" is audit section 5. | Package B and audit section 5. |
| E6 brand in Hebrew | `הזמינו חבר או חברה ל-Better Volunteer` while every title says `עדיף להתנדב`. | Package B (Latin runs). |
| D9 punctuation | ".Keeping the shore clean" on `/he/o/haifa-seaside-cleanup/`. | Audit section 5. |
| SN4 English on Hebrew pages | Haifa's title, tagline, About and day are wholly English. | Audit section 5 and Wave 2 H3. |
| SN3 seed text | "A made-up rude review to moderate." on a public page. The reported space before a comma is a tag-stripping artefact (`events/_day.html:8` has none). | Wave 2 H3. |
| U5, U6, D8 logging hours | The home accordion summary sits at about y 2,315 of a 4,362 px page. The dedicated route takes 10 taps over 4 page loads. The nonprofit on `/hours/new/` is both a link and a button. | Audit section 5 (accordion, about seven steps). |
| E3 eight-hour wall | "8 h to Active" and "8 h to Apple" for the same goal; level 1 names no business. | Audit section 6 and Wave 2 V1. |
| E9 rewards | Sam sees 16 unlocked benefits, each "Nothing chosen yet". | Wave 2 V1 (open PR #255). |
| E8 rhythm | "11 months in a row" with 0 h verified this month and no line saying so. | Wave 2 V4. |
| D6, E2 passport | Sam: "0 of 13 causes stamped"; "Choose my causes" at y 1,757 of 2,543 px. | Wave 2 V3 (stamp for hand-logged hours). |
| SN1, SN2, SN12 nonprofit page | The first screen ends at "Upcoming volunteer days" with no next date; "Details" holds only a city; one review sets the rating. | Wave 2 N1. |
| SN10 status | "Nonprofit" with no registration shown. Hebrew pages do show "IST", which refines package B's time zone item. | Wave 2 N2; note for package B. |
| SN6, SN7 organizer pages | 13 day links with ten "Impact sandbox day" fillers and no "Post again"; no bulk verify. | Wave 2 N3. |

## Not confirmed, or not a defect

- D3: on nora's dark home the progress track ends about 34 px short of the card edge. The bar has an 1,100 ms mask animation, and the shot may have caught it mid-way. Recheck after BR5.
- The progress bar on nora's home measures 3.11 to 1 (light) and 4.17 to 1 (dark). It is a non-text graphic, so the 3 to 1 rule applies and it passes.
- U2 and U3 were reported as WCAG AA failures. They are not: the Find boxes sit inside their labels, and the lone links meet the spacing exception. Both stay as goal-level items in BR2 and BR5.
- E10: the GivingTuesday quest has a real end date and a sponsor, with no countdown or loss framing. Keep it as it is.

## Question for the owner

- The Israeli browse page `/he/nonprofits/` sends volunteers to a waitlist (`/he/waitlist/?as=member`) while `/he/opportunities/` returns 200 and lists 3 days. It also repeats the US claim that every nonprofit in the official registers is listed. Is the waitlist deliberate while Hebrew is a draft (`noindex`)? If not, a one-line slice links to `/he/opportunities/` and qualifies the register claim (SN5).

## What the site does well

- Measured basics are clean on every page measured: 0 text contrast failures, 0 images without alt text, 0 pages with sideways scroll, 0 text under 12 px, exactly one h1 per page, and `lang="he" dir="rtl"` on every Hebrew page.
- Progress numbers agree everywhere: sam's "150 h to Pineapple" and dana's "8 ש' עד אבוקדו" match across home, rewards, profile and levels, and the percentages are arithmetically right.
- The tone is honest and low pressure. Quests say nothing asks a person to come back every day and that a quiet month is fine. Service listings say they were listed by the nonprofit and not checked, with a date. Business grants say the business pays the nonprofit directly.
- Hebrew mirroring is mostly right: chevrons, icons, the hero shape and the active bottom-bar marker all move, and Hebrew times are 24-hour with a zone label.
- The coordinator dashboard gives a clear order (verify count, today, coming up, team), and verifying one entry takes 2 taps from the dashboard.

## Next round

Round 2 reruns the same people and pages after BR1 to BR4 and package B land, adds the missing signed-in measures, and covers dana's and yael's screens with a seat.
