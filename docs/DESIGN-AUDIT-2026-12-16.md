# Better Volunteer design and UX audit, 2026-12-16 (BV-DESIGN-AUDIT-1)

Read-only, measured audit. No app code was changed. Scoring method: `DESIGN-CHECKLIST.md` of the Nomadic Almanac workspace (five dimensions, 0 to 4 each, findings tagged P0 to P3). Settled findings of `docs/AUDIT-2026-12-09.md`, `docs/AUDIT-2026-12-02-SITE.md` and `docs/SCORE-2026-12-14.md` are not repeated; this report adds what those did not measure (layout shift, heading order, label coverage, dark theme contrast, 320 px reflow, keyboard focus per page, leader comparison).

## How it was measured
- Site: the local sandbox (`scripts/sandbox.sh 8771`, `sandbox.sqlite3`, made-up people only). The live site was not driven (it would count a visit). No database was written to apart from the sandbox file.
- Browser: headless Chrome over the DevTools protocol (`scripts/shot.py` CDP client, the measuring JavaScript of `scripts/ui_measure.py` and `scripts/tap_audit.py`, plus a small extra driver kept outside the repo). 21 pages at 375 px and 1440 px; safe-area insets 47 px top and 34 px bottom at 375 px on four pages; dark theme at 375 px on five pages; 320 px reflow on five pages.
- Machine note: the Mac load average swung between 3 and 970 during the run (other sessions), and headless Chrome stalled until `--use-mock-keychain` was set. Because of that, no timing figure (LCP, bytes) is quoted as a result: single readings ranged 176 ms to 2,768 ms on the same page. Layout shift is not time dependent and is reported.

## Scores (0 to 4 each)
| Dimension | Score | Evidence |
|---|---|---|
| Accessibility | 3 | 0 text under 4.5:1 on 19 pages x 2 widths (light) and 5 pages (dark). 0 unlabelled fields, 0 images without alt, one h1 on every page, landmarks and a skip link on every page. Keyboard order clean on 19 pages (the 4 focus flags on Find are a false alarm, see N1). Deductions: one heading level skip (Calendar), 20 px high contact links on the organisation page (below the WCAG 2.2 floor of 24 px), small map attribution links. |
| Performance | 3 | Not re-timed (see machine note), so capped. Layout shift 0 on Home, Find and Join; 0.215 on Opportunities at 1440 px (F4). 18 stylesheet links on every page. The Lighthouse run of 2026-12-12 (95) stands but is not new evidence. |
| Theming and tokens | 4 | 106 CSS files, 14,978 lines. Hex colours only in `palette.css` (80, level and accent colours by design) and the print card (6); no `rgb()` or `hsl()` outside the map vendor file; 2 font sizes in px; 4 `!important` in `base.css`. Dark theme measured at 0 contrast failures on 5 pages. |
| Responsive | 3 | Sideways scroll 0 px on all 21 pages at 375 and 1440 px, and 0 at 320 px on 5 pages (the sandbox switcher bar was the only element past the edge). Safe-area bottom inset is applied (bar grew about 34 px). Deductions: Calendar and Opportunities alignment at 1440 px (F5, F7), 51 day-number links under 44 px at 1440 px (F9). |
| Integrity and UX clarity | 3 | One filled action in the first screen on Home, Join, organisation. Clear four-step language. Deductions: Find filter card takes most of the first screen at 375 px (F6), role card text misalignment (F8), repeated "Log in to join" on every role (F10). |
| Total | 16 of 20 (good) | Rating band 14 to 17. |

## Findings
Tags: P0 blocks a task, P1 WCAG AA failure, P2 annoyance, P3 polish. None is P0.

| Id | Tag | Where | Measured value | Fix direction |
|---|---|---|---|---|
| F1 | P1 (ESTIMATED: spacing exception not checked) | Organisation page contact links (`/en/o/<org>/`, phone and website) at 375 and 1440 px | 5 links 114 to 199 x 20 px (floor 24 px, WCAG 2.5.8) | Give the links `min-block-size` 44 px with padding, in the services part of the organisation page |
| F2 | P2 | Find, Nonprofits tab at 1440 px | 5 "Next volunteer day" links 486 to 505 x 20 px | Same: padded block link or place inside the card link |
| F3 | P2 | Map attribution on Opportunities (375 and 1440 px) | 3 links 90 to 106 x 16 px | Attribution is required text; enlarge the hit area with padding or collapse into one "Map data" link |
| F4 | P2 | `/en/opportunities/` at 1440 px | CLS 0.215 (5 `li.card.day` shift at about 2.05 s) plus 0.025 from `div.nearby-layout`; 0.028 at 375 px | Reserve the card list and map heights before the data arrives |
| F5 | P2 | Calendar at 1440 px | Hero text starts at x 352 (1440 scale) while the filter form and grid start at x 160: two content widths on one page; "Search" button is grey (looks disabled) where every other page uses the blue primary | One container width for hero and body; use the primary button style |
| F6 | P2 | Find at 375 px (`en-find-375-fold.jpg`) | Filter card plus 4 tabs fill most of 812 px; the first result starts at y 585; an empty band under "More filters"; "Use my location" has a different button style from "Show results" | Collapse "More filters" and location into one row; remove the empty band |
| F7 | P2 | Opportunities at 1440 px | Heading, "See the calendar" button and search card stacked left and the map beginning at y 600 | Put the button beside the heading; tighten the gap |
| F8 | P2 | Day page roles (375 px) | "How people join" label at x 41, its value "Instant: people are confirmed at once" at x 81 (40 px indent, wraps to two lines) | Align the definition list to one column at narrow width |
| F9 | P3 | Calendar at 1440 px | 51 day-number links 119 x 32 px (above the 24 px floor, below 44 px) | Make the whole cell the link |
| F10 | P3 | Day page | Each role card repeats a "Log in to join" button (2 on the sampled page) and the sticky "Choose a role" appears above | One log-in prompt above the roles, buttons stay on the cards |
| F11 | P3 | Calendar | Headings h1, h3, h2, h2, h3: one skip (h1 to h3) | Use h2 for the filter group |
| F12 | P3 | Get help | Phone link "988" 39 x 31 px at 375 px | Pad to 44 px |
| F13 | P3 | Safe areas | `viewport` has no `viewport-fit=cover`, so the top inset is not used (header stays at y 0 under a 47 px inset); bottom inset is applied | No change needed while the Home Screen status bar is the default style; revisit if `black-translucent` is ever set |
| F14 | P3 | Every page | 18 stylesheet links per page (`parts*.css`, `components.css`, per-app files) | Concatenate per route at deploy; measure with 4+ interleaved runs before claiming a gain |

Not defects (checked, for the record)
- N1: `tap_audit.py` flags "no visible focus style" on the Find day-card title links at 375 px. The ring is drawn on the whole card (`.find-card:focus-within`, `apps/nearme/static/find/find.css:89`), so focus is visible; the tool only reads the link itself.
- N2: the identical CLS 0.114 on every page in the first screenshot run was caused by the driver deleting the sandbox banner after load. A clean run measured 0 on Home and Find.
- N3: "8:24 p.m.-8:24 a.m." on the seeded "Closet open house" is sandbox data made from the sandbox clock; the other seeded days show correct times. Not verified on live data.
- N4: the "Fewer than 10" tiles on Impact are the intended privacy floor, with a made-up small data set.

What works well: one filled action above the fold; the hero input and button are 44 px or more at 375 px (0 small taps on Home, Join, Login, Levels, Plans, Nonprofits, Businesses); labels on every field; plain, short copy ("There is no password to remember"); tokens with a real dark theme; no cookie banner covering the first screen.

## Leaders (public pages read 2026-12-16)
Pages were read as text; Red Cross returned HTTP 403 again (as on 2026-12-15, `docs/C12-LEADERS-2026-12-15.md`), so it is UNKNOWN. Facts below come from one read each plus the earlier rendered check, so they are ESTIMATED under the three-source rule.
| Leader | Seen | Taken |
|---|---|---|
| Red Cross | Blocked (403) | Nothing; still needs a rendered look |
| Doctors Without Borders | Headline about funding cuts, "Learn more" primary, about eight actions above the fold, a search box, no location field, hard numbers (70+ countries, a 84/15/1 spend split) | Show one trust number block with its source; do not stack eight actions (ours has one) |
| World Central Kitchen | Volunteer page: three named steps (profile, join corps, pick a shift), a search field, charity-rating badges, a "2X Your Impact" donate link | Three named steps already exist on Home ("How it works"); add independent trust badges only when real (owner decision) |
| Amnesty | Lead story plus petition cards, "Donate Now", search, "more than 10 million people", volunteer path is a footer link | A volunteer door that is findable without the footer: ours is on the first screen |
Common point: none of them offers a place field that finds volunteer days near you in the first screen. That is Better Volunteer's strongest first-screen choice. LinkedIn and Facebook (profile and endorsement ideas only): signed-in profiles were not audited here; ideas such as endorsements tied to one skill with a count and a profile-completeness prompt are ESTIMATED from general knowledge and should be checked on the leaders' own pages before any slice.

## Not covered (be honest about the gaps)
- Signed-in screens (member home, Settings, check-in) were not measured here; `docs/SCORE-2026-12-14.md` covers part of them.
- Hebrew and Arabic (right-to-left) were not re-run; Donate is OFF, so no donate flow exists to audit (the Impact page shows no donate button).
- Live production was not driven; timing figures are not claimed.
- Safe-area top inset only matters if the Home Screen app uses a translucent status bar; not proved on a real phone.

## Suggested fix slices (for the owner to choose)
1. BV-A11Y-T (Sonnet medium): F1, F2, F3, F12, F9 tap and link sizes, with `tap_audit.py` extended to 24 px WCAG floor as a guard.
2. BV-LAYOUT-F (Sonnet medium): F4, F5, F6, F7, F8 (layout shift, calendar alignment, Find first screen, role list).
3. BV-POLISH-P: F10, F11, F13, F14.

## Contact sheet (375 px first screen, 1440 px first screen)
| Page | 375 px | 1440 px |
|---|---|---|
| Home | `docs/audit-shots-2026-12-16/en-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-1440-fold.jpg` |
| Find, Opportunities tab | `docs/audit-shots-2026-12-16/en-find-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-find-1440-fold.jpg` |
| Find, Nonprofits tab | `docs/audit-shots-2026-12-16/en-find-_tab-nonprofits-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-find-_tab-nonprofits-1440-fold.jpg` |
| Find, Perks tab | `docs/audit-shots-2026-12-16/en-find-_tab-perks-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-find-_tab-perks-1440-fold.jpg` |
| Opportunities list and map | `docs/audit-shots-2026-12-16/en-opportunities-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-opportunities-1440-fold.jpg` |
| Opportunity (day) page | `docs/audit-shots-2026-12-16/en-opportunities-1-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-opportunities-1-1440-fold.jpg` |
| Organisation page | `docs/audit-shots-2026-12-16/en-o-harvest-table-food-bank-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-o-harvest-table-food-bank-1440-fold.jpg` |
| Join (sign-up) | `docs/audit-shots-2026-12-16/en-join-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-join-1440-fold.jpg` |
| Log in | `docs/audit-shots-2026-12-16/en-login-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-login-1440-fold.jpg` |
| For nonprofits | `docs/audit-shots-2026-12-16/en-nonprofits-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-nonprofits-1440-fold.jpg` |
| For businesses | `docs/audit-shots-2026-12-16/en-businesses-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-businesses-1440-fold.jpg` |
| Levels | `docs/audit-shots-2026-12-16/en-levels-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-levels-1440-fold.jpg` |
| Impact | `docs/audit-shots-2026-12-16/en-impact-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-impact-1440-fold.jpg` |
| Calendar | `docs/audit-shots-2026-12-16/en-calendar-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-calendar-1440-fold.jpg` |
| Get help | `docs/audit-shots-2026-12-16/en-get-help-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-get-help-1440-fold.jpg` |
| Perks | `docs/audit-shots-2026-12-16/en-perks-375-fold.jpg` | `docs/audit-shots-2026-12-16/en-perks-1440-fold.jpg` |

Full-page 375 px:
- `docs/audit-shots-2026-12-16/en-375-full.jpg`
- `docs/audit-shots-2026-12-16/en-find-375-full.jpg`
- `docs/audit-shots-2026-12-16/en-join-375-full.jpg`
- `docs/audit-shots-2026-12-16/en-o-harvest-table-food-bank-375-full.jpg`
- `docs/audit-shots-2026-12-16/en-opportunities-1-375-full.jpg`

Safe-area insets 47 / 34 px, 375 px:
- `docs/audit-shots-2026-12-16/en-375-safe-fold.jpg`
- `docs/audit-shots-2026-12-16/en-find-375-safe-fold.jpg`
- `docs/audit-shots-2026-12-16/en-join-375-safe-fold.jpg`
- `docs/audit-shots-2026-12-16/en-opportunities-1-375-safe-fold.jpg`

Dark theme, 375 px:
- `docs/audit-shots-2026-12-16/dark-en-375.jpg`
- `docs/audit-shots-2026-12-16/dark-en-find-375.jpg`
- `docs/audit-shots-2026-12-16/dark-en-join-375.jpg`
- `docs/audit-shots-2026-12-16/dark-en-nonprofits-375.jpg`
- `docs/audit-shots-2026-12-16/dark-en-opportunities-1-375.jpg`

States: `docs/audit-shots-2026-12-16/join-empty-submit-375.jpg` (empty submit; the browser's own validation bubble is not captured), `docs/audit-shots-2026-12-16/home-focus-375.jpg`.
(The yellow "Test site: made-up people" bar in the last three groups is the sandbox switcher, not part of the product.)
