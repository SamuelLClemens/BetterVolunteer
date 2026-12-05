# Board round 2 (2026-12-05): re-check of BR1 to BR8

Read-only re-verification on `main` at `63c39cdb`. The sandbox site ran locally on port 8772 (not reseeded). Pages were opened in headless Chrome at 375 and 1280 px, light theme. People used: fresh.volunteer (new, 0 hours), maya.park (24 verified hours), dana.cohen (12 hours), coordinator (Harvest Table Food Bank), cafe.owner (Sunrise Cafe). The round 1 names nora, sam and bea map to the first, no exact match, and the last of these. "Measured" means a number read from the live page with a script; "seen" means looked at in a screenshot only.

## Result by finding

| BR | Criterion (short) | Result | Evidence |
|---|---|---|---|
| BR1 | Every aria-describedby id resolves; errors carry aria-invalid and an error id; Date defaults to today | PASS | Measured on `/en/hours/new/?org=riverside-garden-collective`: 3 references, 0 dangling. `/he/hours/new/?org=nonprofit`: 1 reference, 0 dangling. A posted empty form gave `aria-invalid="true"` and `aria-describedby="id_start_helptext id_start_error"` with `id_start_error` present (same for End). Date input has `value="2026-12-05"` (today). The unit test was not run. |
| BR2 | Four Find tabs visible at 375 px, EN and HE; filter rows at least 44 px, boxes at least 20 px | PASS | Measured: at 375 px the tabs wrap to two rows, all four inside x 16 to 359 (EN) and x 18 to 359 (HE), each 44 px high; no sideways scroll (scrollWidth 375). 28 filter rows, minimum height 44 px, boxes 20 px, EN and HE. Seen in screenshots. |
| BR3 | No First steps card for an established volunteer; new volunteer still has it; step buttons named; profile label | PASS | Measured: first-steps text count is 0 on home, quests and profile for maya (24 h) and dana (12 h); the fresh volunteer still sees it (1 of 5 done). Button labels are Choose causes, Save a search, Find a day, Open your next day (distinct). The check-in step links to `/en/find/` (the fresh volunteer has no joined day; the joined-day link was not tested). Profile tile reads "Causes stamped" and links to `/en/passport/`. The 1,280-hour volunteer does not exist in this sandbox; the hand-logged-hours test was not run. |
| BR4 | Funder link at least 16 px from the start edge; headings start-aligned; first Verify button above the bottom bar at 375x812 | PASS | Measured: funder link x 16 to 205 (EN), x 244 to 359 (HE, so 16 px from the right edge). Both h2 headings compute `text-align: start`. Verify button y 693 to 741; bottom bar starts at y 748, so 7 px clear. The Hebrew Verify button was seen but not measured. |
| BR5 | Selector fixed; no stand-alone link, account menu item or mini-calendar link under 44 px | PASS (one note) | Selector in `static/css/parts.css:74-76` reads `[dir="rtl"] .thermo, [dir="rtl"] .progress`. Measured at 375 px on the fresh volunteer's `/en/home/` and `/en/hours/new/`, and dana's `/he/quests/` (375 and 1280): no stand-alone link or menu item under 44 px. Account menu items are 174 x 44; the skip link is 150 x 44. Note: the Account menu button is 42 x 44 (2 px narrow). The home Log hours labels are 22 px high, which round 1 put out of scope. The sandbox person switcher is under 44 px; it is test only. The `.progress` wipe direction was read in CSS, not seen animated. |
| BR6 | Run named in one unit on profile and quests; count strings use singular and plural in Hebrew | PASS (partial check) | Measured: profile says "1 month in a row", quests says "Monthly rhythm: 1 month in a row"; the weekly figure is labelled "Longest weekly run: 4 weeks in a row" (dana). In Hebrew the count 1 reads "עמותה" (singular), not "עמותות". The plural forms in Hebrew (2 or more) were not seen, because no sandbox person has two nonprofits on the profile. Hebrew phrase "חודש 1 ברצף" is read as a heading; wording is for the native review (T1). |
| BR7 | `--radius-pill` exists and is used; level and accent colours are tokens; hex outside tokens.css only print card and mask | PASS (notes) | `--radius-pill: 999px` is at `static/css/tokens.css:116` and used 28 times. Hex values outside `tokens.css` are only in `static/css/palette.css` (a sibling file the header explains: tokens.css is at its line limit), `cardprint.css` and the `#000` mask at `parts.css:70`. Notes: level colours are one value per level, not light and dark pairs (the file says a test proves contrast in both themes); 3 raw `border-radius: 999px` remain in `apps/events/static/events/calendar.css` (lines 72, 162, 224). Read from source, not from a rendered page. |
| BR8 | Community names on their own line; one filled dashboard button; tier and plan each explained in one line; "Active" links to levels | PARTIAL | Community: measured at maya's `/en/home/`, the name link is 291 px wide at 375 and 572 px at 1280, on one line beside the avatar (PASS). Dashboard: the left column has one filled button (Sponsorship options) with Business profile and Team outlined (PASS), but the Your pledge card below adds a second filled button, Scan a member card (seen). Plan is explained ("A plan is a paid sponsorship of Better Volunteer."). No line explains the tier: the public page shows the "Supporter" chip and the dashboard text has no tier or Supporter wording (FAIL, text search of both pages). "Active" on the public page links to `/en/levels/` (PASS). |

Note on BR8: the tier line is left out on purpose while `tiers_enabled` is OFF (no claim for an OFF feature); it is added when tiers go live.

## New findings

- N1. `/en/o/harvest-table-food-bank/manage/verify/` at 375 px: bottom bar labels break mid-word ("Dashboar d", "Volunteer s"). Seen in the 375 px screenshot. Low to medium.
- N2. Same bar in Hebrew is fine (seen), so N1 is an English width issue on the nonprofit bar.
- N3. Maya's `/en/home/` at 375 px, "Meet people" card: the links "Choose who can find you" and "Invite a friend" sit side by side with almost no gap (seen, not measured).
- N4. Account menu button is 42 px wide against the 44 px goal (measured, 375 px).
- N5. The business dashboard has two filled buttons in different cards (see BR8). Low.
- N6. Seed text "Serving lunch" is English on the Hebrew verify card (seen). It is made-up data, so probably not a product defect.

## Not checked, and why

- The round 1 people sam (1,280 hours) and the exact nora and bea names: this sandbox has no such users, so same-kind users were used.
- BR3 check-in link for a person with a joined day, and the hand-logged-hours test: not exercised.
- BR6 Hebrew plural forms of 2 or more: no matching sandbox data.
- Dark theme, Hebrew business dashboard, and iPhone safe-area insets: outside this round.
- Unit tests and guards (`uv run pytest`): not run, by instruction to stay read-only and light.
- No live site was visited; everything ran against the local sandbox.
