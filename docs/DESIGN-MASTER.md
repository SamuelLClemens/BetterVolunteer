# Better Volunteer: design master (merged 2026-12-18)

One organised page that merges every Better Volunteer design document, audit, plan and standing owner rule about look, feel and ease of use. Nothing was deleted: the originals stay where they are and are listed in section 9. This is a map and a decision record, not a replacement for the measured detail inside each source.

Reading basis: the working copy of `docs/` in this checkout (branch `feat/hero-parallax`, behind) plus `origin/main` at 9a761b81 (read with `git show`, no fetch). Newer files that exist only on `origin/main` are marked "(origin/main)". Where a fact has fewer than three sources it carries the label ESTIMATED, as in the sources.

Contents: 1 purpose and status, 2 brand and visual language, 3 method, 4 per-screen decisions, 5 open audit findings, 6 skills and knowledge, 7 plan and slices, 8 open owner decisions, 9 source index. Section 4 ends with a Conflicts note.

## 1. Purpose and status

- Purpose: one place an agent reads before any Better Volunteer design slice (this also seeds the project `DESIGN.md` that the owner asked for on 2026-12-17; no `DESIGN.md` exists in the repo yet, see slice DM-1 in section 7).
- Product: bettervolunteer.org, server-rendered Django, no Node, no build step, strict CSP, self-hosted fonts. English live; invitation-only sign-up; many parts ship OFF behind switches (`docs/SWITCHES.md`). Source: `CLAUDE.md`.
- Deploy: a merge to `main` deploys nothing by itself; `main` goes live once a day at 04:23 UTC. Source: `CLAUDE.md`, upgrade plan 5c.
- State on 2026-12-18:
  - The whole-site look approved on 2026-12-11 is built. BV-UI1 to BV-UI10 are merged (origin/main log, section 7).
  - After that: home place search (BV-HOME1), Join "what happens next" line (BV-J2), pressed and working states (BV-C12b), tap and focus work (BV-A11Y-T, BV-A11Y2), Find first-screen work (BV-FIND2, BV-FIND3), one fitted button on member home (BV-NEXT1), Rewards and My hours in pages (BV-REW2), home in the 2018 voice (BV-HOME2).
  - Not built: council slices BV-TRUST1 to 3, BV-VOICE1, BV-LOOP1, BV-LOGO1 and 2, BV-PAR0 (not found on origin/main; the handoff says BV-VOICE1 is not on main). The private chat beyond CH3 is not built.
- Last measured score: design audit 16 of 20 (`docs/DESIGN-AUDIT-2026-12-16.md`, origin/main). Leader comparison C12 held at 7 of 10 because only two of four leaders rendered (`docs/C12-LEADERS-2026-12-15.md`).
- Standing owner decisions that shape design (dates are the owner's):

| Date | Decision | Source |
|---|---|---|
| 2026-12-10 | Models are large reputable humanitarian sites: International Red Cross, Doctors Without Borders, World Central Kitchen, Amnesty (site and app). Also: ask which sites are most widely accepted as best designed and most user friendly, and use them | memory `design-model-best-designed-sites` |
| 2026-12-11 | Look approved: "Yes, build it" (BV-OWN-DESIGN) | `design-whole-site.md` section 8 |
| 2026-12-11 | Rule 1: "just dont change the logo or the crowd background" | `design-whole-site.md` 5.3 |
| 2026-12-11 | Rule 2: the other country only on a map, never a row or chip on Find; amended 2026-12-12 (see Conflicts) | `design-whole-site.md` 5.3, `COUNCIL-2026-12-12.md` section 6 |
| 2026-12-11 | Language button shows one flag per language, with safeguards | `header-design.md` |
| 2026-12-08, 2026-12-09 | Signal is the privacy model; chat is private, not saved, a report carries no words | memory `privacy-model-signal-not-social-networks`, `chat-signal-design.md` 6b |
| 2026-12-17 | Home in the first site's 2018 voice over the visible crowd; "Join the revolution" approved | `HOME-COPY.md` (origin/main) |
| 2026-12-17 | Per-project `DESIGN.md`; check a dependency before adopting; no outside UI connector without the owner | memory `design-brief-and-choiceful-libraries` |
| 2026-12-18 | Design order Zimpost, Mekonging, then Better Volunteer; Council skill not installed; one `DESIGN.md` per project, no design-intelligence folder | upgrade plan section 6 |

## 2. Brand and visual language

### 2.1 Brand non-negotiables (never edit in a design slice)
- The logo files and markup (`_header.html`, `brand_mark`), the crowd hero image with its wash and the way the page draws it (`hero-crowd-*.webp`, `home.html`, hero CSS), and the words "Amplify Your Altruism". Source: `design-whole-site.md` 5.3, `VISION.md` section 9, `CLAUDE.md`.
- The mascot ("the guide") is a replaceable kit, shown in empty states, first steps and celebrations, motion off under `prefers-reduced-motion`. Source: `VISION.md` section 9, `MASTER-PLAN.md` section 22.
- Legal, consent, privacy, donation and age wording is never changed by a design slice; it belongs to the owner and counsel (Omer Hanegbi or Omri Siri). Source: upgrade plan 5c, `design-whole-site.md` section 9.

### 2.2 Tokens (shipped in `static/css/tokens.css` by BV-UI1, #350)
- Type, six sizes: 14, 16, 18, 20, 24, 30 px at 375 px; at 900 px and wider the top three are 22, 32, 44 px. Line height 1.5 text, 1.2 headings. Shipped names `--t-1` to `--t-6`.
- Fonts: Inter and Noto Sans Hebrew, self-hosted, confirmed loaded on every mock page.
- Spacing `--s-1` to `--s-8` = 4, 8, 12, 16, 24, 32, 48, 72 px. Radius `--r-1` 8, `--r-2` 12, `--r-3` 16 px, plus pill. `--tap` 48 px (44 px is the floor). Content width 72rem.
- Colour roles as light and dark pairs: background, surface, text and muted text (7:1), line and strong line (3:1 for controls), `--primary` with `--on-primary` (the one filled action), `--tint` (selected chip, header Join, date block), link and focus, good and warn with tints, `--ink-panel` (always dark), `--accent` (decoration only).
- Mapping to the three track colours: `--primary` is the track text colour (volunteer sky deep, nonprofit cape red, business dark gold); `--tint` is the page accent at 14 percent over the surface. Measured `--on-primary` on `--primary`, light and dark: volunteer 8.45 and 12.61, nonprofit 8.22 and 9.10, business 9.41 and 11.61 (`apps/core/tests/test_tokens.py`).
- Hard limits: at most 6 font sizes per page, 0 tap targets under 44 px (WCAG 24 px is the audit floor), 0 text under 4.5:1, 0 sideways scroll at 375 and 320 px, one filled action per first screen. The 6-size limit is the brief's, not the leaders' (Amnesty 7, Idealist 6, WCK 12 to 13, MSF 11 to 16).
- Code constraints: logical properties only (right-to-left needs no second sheet), no inline style or script, no outside host, safe-area insets on fixed bars. Source: `design-whole-site.md` 5.3.

### 2.3 Colour and look history
- 2026-11-24: look A "Bright community" chosen (teal primary, coral accent, soft cards). Source: `MASTER-PLAN.md` section 17 item 6, `VISION.md` section 9.
- 2026-12-11: the shipped look is sky blue on cream with track colours (tokens above). See Conflicts. Dark theme is real, not an inversion: measured 0 contrast failures on 5 pages (`DESIGN-AUDIT-2026-12-16.md`).
- Rule from the audit: colours come from tokens; hex values only in `palette.css` (level and accent colours) and the print card.

### 2.4 Motion and states
- Quiet. Pressed tint on `.day-card` and `a.row-item`; a sent form is marked `aria-busy`, cannot be sent twice, clears after 10 seconds or on back-button restore, and never clears typed values (BV-C12b, `C12-LEADERS-2026-12-15.md`).
- `prefers-reduced-motion` gets a useful alternative, not a blanket kill (`DESIGN-CHECKLIST.md` 3).
- Mascot or logo float: a few cycles on hero placements only (council proposal, not built).

### 2.5 Voice
- Plain, short, gentle. Examples kept: "There is no password to remember", a "what happens next" line above the Join button. Home follows the 2018 wording (`HOME-COPY.md`); claims without three sources (rewards, discounts, counts) are not used.
- No em dashes in any text the owner reads (global rule 6b).

### 2.6 Models and what each gave
| Model | What was taken | Source |
|---|---|---|
| Red Cross, Doctors Without Borders, World Central Kitchen, Amnesty | Verified impact numbers from a floor; one strong primary action; a findable volunteer door; three named steps (WCK); honest "what we keep" lists | `design-whole-site.md` section 3, `DESIGN-AUDIT-2026-12-16.md` leaders |
| Idealist, Points of Light (task flow only) | Place field and radius with no account to search; passwordless email link; facts before the apply button | `UX-REVIEW-2026-12-10.md` |
| Signal | Privacy and chat model: keep little on the server, message requests, block and report on one screen | `chat-signal-design.md` section 3 |
| LinkedIn and Facebook | Only for the social parts: profiles, endorsements, a feed | memory `privacy-model-signal-not-social-networks`, `VISION.md` section 9 |
| Leaders general (GOV.UK, Google Calendar, Duolingo, others) | Number ranges and patterns only | `/Users/zim/Claude Code/reports/design-leaders-2026-12-10.md` |

- Limit: redcross.org, icrc.org, doctorswithoutborders.org, amnestyusa.org, ifrc.org refused the automated browser, so their layout numbers are unknown and never quoted. Only WCK and Amnesty rendered at 375 px (cookie and language dialogs covered 30 to 50 percent of the first screen; headlines cut at the edge).

## 3. Method

1. Leaders as the model: name the leaders of the field and the general leaders, give 3 independent sources for each, say what was taken and what was not. Take patterns, never brand, art or text. A pattern counts as "leaders do this" only when at least 3 of 4 show it; less is ESTIMATED.
2. Read first: this file, tokens, the part named in the slice, `DESIGN-CHECKLIST.md` (workspace `docs/`, written for the Nomadic Almanac; its general parts apply, its retro-map brand rules do not).
3. Evidence audit before design: screenshots at 375 and 1440 or 1280 px, light and dark, English and Hebrew, made-up sandbox data only. Mark each problem CONFIRMED, SUSPECTED or UNTESTED.
4. Three isolated directions (three subagents that do not see each other, Sonnet or Haiku), each a rendered screenshot of the same real page, each naming the leader and what it did not copy. Pick by fit to the main task; show picture pairs to the owner with a recommended one (owner is a visual learner).
5. Build the main journey first with every state: loading, empty, error, success.
6. Fresh-context critic (did not build it) scores the screenshots with the weighted scorecard: finish the task 20, easy to use 15, looks like itself 15, organised around the user 10, controls and motion 10, phone 10, accessibility 5, speed 5, trust 5, reliability 5. Pass 85 of 100 and no serious fault. At most 3 rounds. If under 85, ship nothing worse than today and report. Source: upgrade plan section 3 (adopted by the owner 2026-12-18 as the standing method; "approved plan plus first brief", not each rule, per memory `design-loop-fresh-critic`).
7. Proof on the real screen: headless Chrome over DevTools at 375 px (320 px too). Numbers from `scripts/ui_measure.py`, `scripts/tap_audit.py`, `scripts/shot.py`, `scripts/check_sideways.py`. The Browser pane is always hidden, so it is not proof.
8. Technical audit 0 to 4 on accessibility, performance, theming, responsive, integrity; tag findings P0 to P3. Speed claims need 4 or more interleaved runs; none are made in the design sources.
9. Record lessons in `DESIGN.md` under "Lessons".
- Public repository: nothing from the private audit folder, no security or operations detail, no personal data in a commit, PR or screenshot (`HANDOFF.md`, upgrade plan 5c).

## 4. Per-screen and per-feature design decisions

### 4.1 Header (BV-HDR1 #348; `docs/header-design.md`)
- Logo unchanged; menu at 1280; Log in outline, Join tinted; flag-and-code language button; gear Settings button. Two controls, each at least 44 by 44 px, visible focus, accessible name, logical properties.
- Language shows its own name in its own script in the menu; a flag is never the only cue (code and text name stay). The owner chose "One per language" although the leaders and 5 accessibility sources do not use flags; only English (US flag) and Hebrew (Israel flag) have one, others show a globe and code. Table: `apps/core/flags.py`. The W3C Q&A pages answered 404 on 2026-12-11: verify before quoting W3C to a client.
- Not taken: first-visit language modal (Amnesty), script-driven dropdowns (MSF), footer-only settings.
- Fits at 375 and 320 px for visitor and member (BV-UI2 #352).

### 4.2 Home (`design-whole-site.md` 6, 8; `HOME-COPY.md`)
- Crowd hero and wash stay as shipped (rule 1). Place search leads (BV-HOME1: field near y 310, button near y 366 at 375 px); until a market has days it shows "Tell me when days open near me" and "See how it works".
- 2018 voice: headline, "A network of volunteers, nonprofits and businesses building stronger communities", three cards, How it works (Volunteer, Get verified, Level up), "Join the revolution". The guide waves.
- One Log in above the fold on a phone (BV-UI4 #359); type scale of 6 sizes.
- Open: impact numbers block only from the floor of 10 verified hours; trust badges only when real (owner decision).
- Country map at the bottom of home and landing pages, at most 40rem wide (council decision 1, built in BV-SEP1 era per `HOME-COPY.md`).

### 4.3 Find, Opportunities, map (`design-whole-site.md`; `UX-REVIEW-2026-12-10.md`; `DESIGN-AUDIT-2026-12-16.md`)
- Compact search: place and the one filled button on one row; distance, Online only and location beneath; filter chips; day cards with a date block; empty-state button in the first screen. No country row anywhere (rule 2).
- Results come first (BV-FIND2 #384); tabs on one row and first result higher on a phone (BV-FIND3 #390): English first result 545 px (goal 560 met); Hebrew 641 px because a 96 px machine-translation notice sits above (open: does the goal count it).
- Open: card chips and place under the title (BVA-06.9), a "Where" field to fix at 1440 px (F5 to F7 below), CLS 0.215 on Opportunities at 1440 px (F4).

### 4.4 Day page (BV-UI5 #356)
- Facts before everything (Idealist order): title, summary card with places left, people going and the one filled action; fact list (When, Where, Who can come, Bring, How hours are confirmed); the invite comes after the roles. 44 px organisation link. Details at y 580 at 375 px after fix 4.
- Open: one log-in prompt above the roles instead of one per role (F10); role list alignment at 375 px (F8).

### 4.5 Join and Log in (BV-UI6 #357, BV-J2 #367, fix 2 of the UX review)
- Passwordless: email code, passkey as secondary. Short form, submit in the first screen at 375 px, a "what happens next" line above the button. Date of birth is asked (BVA-16 age rule); the line saying why and the consent line are owner and counsel wording.
- Waiting list shows 5 inputs to a volunteer, 8 for a nonprofit or business, using `:has()` (a browser without it shows all, as before). Form 747 px against 998 px.

### 4.6 Signed-in home (BV-UI7 #361, BV-NEXT1 #385)
- One filled button that fits the person: find a day, open the next one, or check in and out; no empty Now and Next pair; stores nothing in the browser. The "25%" contrast fault (3.11:1) is fixed.
- Open: BV-WARM1, a small first moment after the first verified day. BV-RETURN (remember the last place) would be the first browser storage and changes the "no cookies" wording: owner and counsel first.

### 4.7 Settings (BV-UI8 #360, BV-CTRY1 #349)
- Grouped list rows (56 px, chevron, danger row in brick). The country map is the last block of Settings; it is the only place one site shows the other country.

### 4.8 Organisation page (BV-UI9 #362, BV-UI10 #363)
- Leads with one filled jump to its days; banner, logo, Follow and Share, facts card, date-block days; reviews never in thin columns; one left edge. Contact links padded to 44 px (BV-A11Y-T #382).

### 4.9 Levels, Rewards, My hours
- Levels compact ladder (BV-UI10): target under 3,000 px at 375 px (was 4,947). Rewards shows the next three levels first, 3,956 px at 375 px against a 4,000 px goal; My hours in pages of ten (BV-REW2 #391).
- Open: the Locked chips for a visitor (BVA-06.4), dark at 1280 px and dark right to left not checked.

### 4.10 Calendar (`docs/calendar-design.md`, package D)
- Full calendar per country, observances from one file per country (`data/countries/<cc>/observances.json`, never a shared file, never fallback); dates by rule (fixed, nth weekday, Hebrew by `hebcal.py`); "Estimated date" label when fewer than 3 agreeing sources; a country feed `.ics` with no personal data. Observances never change a cell's count.
- Open design faults: two content widths and a grey (unstyled) Search button at 1440 px (F5, BV-CALBTN); heading skip fixed in BV-A11Y2; 51 day-number links 32 px high at 1440 px (F9, BV-A11Y-T).

### 4.11 Map door and country separation (`docs/map-door-design.md`, BV-CTRY1, BV-SEP1 #351)
- The two sites share nothing. One world-map door (inline SVG dot grid, live countries ringed, text list as the keyboard path, `dir="ltr"`, no third-party tiles). `door_only` now ships ON, so the live USA site has no switch, cookie or language guess. Copy per host.

### 4.12 Chat (`docs/chat-signal-design.md`; design only except CH3)
- Conversation screen shipped (BV-CH3 #333) but the chat is not open to members. Chosen model: option F on C: locked in the browser, the server holds only undelivered locked messages, a report carries no words (sender id and one-time number), staff act on counts of different reporters (proposal from 3 in 30 days, numbers DRAFT).
- The honest-wording rule: never promise "not even we can read it" (a website sends its own code on each visit); say "locked on your device, we do not keep your messages".
- Opening the chat waits for CH11, CH12, CH8 and CH1 together. Under-18 rule is OPEN (item 625). Day chat and business messages stay OFF.

### 4.13 Languages, right to left, dark
- Hebrew uses the same files with `dir="rtl"`; Hebrew time ranges need a native reviewer (they read "12:00 - 9:00" visually). Nine machine translations flagged; native review is slice T2. Follow-up F1: Hebrew pages looked shifted about 300 px at 1280 in captures; cause unexplained, not trusted (`design-whole-site.md` 4.2, 10).
- Dark 375 px after UI4 to UI10: nothing broke. Not checked: dark at 1280 px, dark right to left, staff review queue with real rows.

### Conflicts note (newest source preferred)
1. Look: teal and coral "look A" (2026-11-24, `MASTER-PLAN.md`, `VISION.md`) against sky blue on cream with track colours (2026-12-11 approved, shipped). Preferred: the 2026-12-11 look. `VISION.md` section 9 is history for the mascot and brief only.
2. Country on the site: Settings only (2026-12-11) amended by the council on 2026-12-12 to the bottom of home, landing pages and Settings. Preferred: 2026-12-12. Still no row on Find.
3. Header: `header-design.md` puts the country switch in Settings and above map rows; BV-CTRY1 and BV-SEP1 later removed it. Preferred: the later builds.
4. Hero: the home mock (strip photo on a solid ink panel) is superseded by rule 1. Separately, `HOME-COPY.md` says the layered crowd was "first built on `feat/hero-parallax`" and merged with BV-HOME2 (#388), while the upgrade plan of 2026-12-18 says that branch holds one unshipped commit that touches the locked hero and "is kept, not built on". Not resolved here; the owner or the next slice checks `git log origin/main -- apps/pages` and records the answer.
5. Hero line case: council decision 4 says sentence case "Amplify your altruism" (to be done in BV-TRUST1, not found on main); `HOME-COPY.md` and the brand rule keep "Amplify Your Altruism". Preferred: the written brand rule until BV-TRUST1 ships.
6. Slice status: `PLAN.md` line 1321 (in the working copy) says "BV-UI4 and BV-UI6 to BV-UI10 follow"; `origin/main` log shows all merged. Preferred: the log.
7. Leaders: `UX-REVIEW` and `design-whole-site.md` use Idealist and Points of Light for task flow; the owner's 2026-12-10 rule names the four humanitarian sites. Both are kept, each for its own job.
8. Chat privacy: the plain-text staff reading of a reported message (today) ends when encryption ships (`chat-signal-design.md` 6b.1).

## 5. Audit findings still open, ranked

Ranking: P0 blocks a task (none), P1 WCAG AA failure, then by live and measured size. Status is from the files read; "built" means in a PR in `PLAN.md` but not independently re-measured.

| Rank | Id | Where | Finding and measured value | Status |
|---|---|---|---|---|
| 1 | F1 (P1, ESTIMATED) | Org page contact links | 5 links 114 to 199 x 20 px, floor 24 px | BV-A11Y-T #382 built; re-check live after deploy |
| 2 | BVA-06.1, 06.7, 06.8 | Opportunities, Home, Join | First-screen button at y 710; Log in three times on home; checkbox misaligned, nothing said after "Email me a code" | UI3, UI4, UI6, J2 shipped; re-measure |
| 3 | F6 | Find at 375 | Filter card filled most of the screen; first result at y 585 | BV-FIND3 #390: 545 px in English; Hebrew 641 px open |
| 4 | F4 | Opportunities at 1440 | CLS 0.215 (cards shift at about 2.05 s); 0.028 at 375 | Open |
| 5 | F5, F7, BV-CALBTN | Calendar, Opportunities at 1440 | Two content widths; grey Search button; heading and button stacked, map starts at y 600 | F5 button open; BVA-06.10 one left edge built for org page only |
| 6 | F8, F10 | Day page | Role list indented 40 px and wraps; "Log in to join" repeated per role | Open |
| 7 | F3 | Map attribution | 3 links 90 to 106 x 16 px | BV-A11Y-T built; attribution text is required, so a hit area fix only |
| 8 | F2, F9, F12 | Find nonprofits tab, calendar day numbers, "988" | 20 px links; 51 links 32 px high; 39 x 31 px | BV-A11Y-T built (24 px guard added to `tap_audit.py`) |
| 9 | UX 7, 9 | Empty states, Nonprofits headline | Two empty states for one case; "Log in to save this search" is a dead end while sign-up is invitation only; headline promises a search the page lacks | Open, owner wording (BVA-06.2, 06.5) |
| 10 | UX 11, 14 | Nonprofit page review, cards | Review 224 px wide; no cause chips, "places" and "spots" mixed | Review fixed in UI10; chips open (06.9) |
| 11 | F14 | Every page | 18 stylesheet links per page | Open; measure with 4 or more interleaved runs before claiming a gain |
| 12 | F11, F13 | Calendar headings, `viewport-fit` | Heading skip (fixed in BV-A11Y2); no `viewport-fit=cover`, top inset unused | F13 no change while the status bar is default; not proved on a real phone |
| 13 | F1 (Hebrew) | `/he/` at 1280 | Page drawn about 300 px right in captures | Unexplained; second capture method needed (slice BV-UI10 follow-up) |
| 14 | Gaps | Signed-in staff and organisation screens, right to left, dark at 1280 | Never reviewed (BVA-06.11) | Open |

- Also open from `AUDIT-2026-12-09.md`: category 16 design and ease of use scored 6.5 then (no screenshot review); the review and fixes since are the BVA-06 and 2026-12-16 audits. Category 4 layout at 375 px: the old "0 px overflow" readings were wrong (`scrollWidth` against a growing `innerWidth`); `clientWidth` is now used and `scripts/check_sideways.py` guards it (BV-P1 #353).

## 6. Skills and knowledge learned

- Measure width with `clientWidth`, not `innerWidth`, under phone emulation; keep a guard that fails the build (BV-P1).
- Tap-target audits need the 24 px WCAG floor as a guard and a separate 44 px design target; inline links count.
- A focus ring drawn on a card (`:focus-within`) is correct; the audit tool reading only the link flags it falsely (N1 of the audit).
- Leader sites block automated browsers (403, "Access Denied"); a design claim from a leader needs a rendered look or is ESTIMATED. Their pages carry cookie and language dialogs that cost 30 to 50 percent of the first screen, which the site avoids by setting no cookies.
- Specificity bugs hide contrast: `.empty a` outranked the button's own colour (3.48 to 1 light, 1.61 to 1 dark, fixed to 7.85 to 1). Check every `.btn` inside a container that styles links.
- Use progressive CSS (`:has()`) only where the fallback is the old, working page.
- Machine-load noise: Mac load swung 3 to 970 during the audit; layout and contrast numbers are time-independent, timing numbers are not quoted. Run one Chrome at a time.
- Mocks end in `.htm` because the guard demands a Django purpose comment in every `.html`.
- The design that wins is the one with one filled action, facts first, and a plain "what happens next" line (Idealist, Points of Light, WCK).
- Libraries: the video's React and Tailwind parts do not fit (Django, no build, strict CSP). Adopt only: one short `DESIGN.md`, name the exact native or in-house part (`<dialog>`, `popover`, `<details>`, `parts-v4.css`), check last release, licence and weight before any dependency, no outside component gallery or connector without the owner. Source: `/Users/zim/Claude Code/reports/ui-libraries-lessons-2026-12-17.md` (a single video, ESTIMATED).
- Habits to avoid (`DESIGN-CHECKLIST.md` 4): identical icon-heading-text card grids, big-number hero blocks as structure, gradient text, glass as decoration, emoji as icons, modals for non-blocking tasks.
- Flags are not language symbols (W3C and 4 more sources); the project keeps the owner's flags with a code and a name beside each.
- Privacy honesty: a web page cannot promise unreadable messages; say what is kept.

## 7. Plan: ordered slices

Status key: SHIPPED (PR), BUILT (in `PLAN.md` as built, PR not read), OPEN. Model rule: Sonnet medium for build, Opus high for the encryption study and locked messages, Haiku for translation drafts.

### 7.1 Shipped design slices
| Id | What | Done criterion | Status |
|---|---|---|---|
| BVA-04, BVA-05 | Tap audit, safe-area and radius leftovers | 5 targets fixed; screenshots with insets | SHIPPED #336, #338 |
| BVA-06 | Screen review of 12 pages, five fixes | Contrast 7.85:1; waiting list 5 inputs; Find card y 1,000; invite order; steps 440 px | SHIPPED #343 |
| BV-HDR1 | Flag language button, Settings button | Two 44 px controls | SHIPPED #348 |
| BV-CTRY1, BV-SEP1 | Country only on the map; hosts never name each other | Tests per host | SHIPPED #349, #351 |
| BV-UI1 | Tokens and `scripts/ui_measure.py` | 6 contrast pairs at least 4.5:1 | SHIPPED #350 |
| BV-UI2 | Shared parts `parts-v4.css`, header at 320 px | `/en/styleguide/` shows every part | SHIPPED #352 |
| BV-P0, BV-P1 | Sideways-scroll guard at 375 px, honest overflow | Guard fails at 97f99804, passes after | SHIPPED #353 |
| BV-UI3, 5, 4, 6, 8, 7, 9, 10 | Find, day, home type scale, sign-up, Settings, member home, org page, Levels and left edge | Per row of `design-whole-site.md` section 8 | SHIPPED #355, #356, #359, #357, #360, #361, #362, #363 |
| BV-C12, BV-C12b | Leader side by side; pressed and working states | Two of four leaders rendered | SHIPPED #365 and a commit without a PR number in the log (62024726) |
| BV-J2 | "What happens next" on Join | Line above button at 375 px | SHIPPED #367 |
| BV-HOME1 | Place search leads home | Field above y 667 | SHIPPED #369 |
| BV-DESIGN-AUDIT-1 | Measured design audit, 16 of 20 | Report in `docs/` | SHIPPED #377 |
| BV-L6, BV-A11Y-T | 44 px link; tap targets and 24 px guard | 0 taps under 24 px | SHIPPED #378, #382 |
| BV-FIND2, BV-NEXT1, BV-A11Y2, BV-FIND3, BV-HOME2, BV-REW2 | Results first; fitted button; names and focus; shorter Find head; 2018 voice home; Rewards in pages | First result 560 px or less; Rewards under 4,000 px | SHIPPED #384, #385, #389, #390, #388, #391 |
| BV-CH3 | Conversation screen | Both directions, reply, block rules | SHIPPED #333 (chat closed to members) |

### 7.2 Open slices, in order
| Order | Id | What | Done when | Waits for |
|---|---|---|---|---|
| 1 | DM-1 | Seed the repo `DESIGN.md` from sections 2 and 3 of this file (under 150 lines) | An agent reads it in under a minute; linked from `CLAUDE.md` | Nothing |
| 2 | BV-DESIGN2 | Score five key screens (home, Find, day, join, member home) with the fresh critic, redesign the lowest through the three-direction loop | Critic 85 or more at 1440 and 375, five scores and three directions on the owner desk | Order: after Zimpost and Mekonging (owner, 2026-12-18); brief in upgrade plan 5c |
| 3 | BV-CALBTN, BV-LAYOUT-F remainder | Calendar Search button style; F4, F5, F7, F8 | Seen light and dark at 375 and 1280; CLS under 0.1 | Nothing |
| 4 | BV-POLISH-P | F10, F11, F13, F14 | One log-in prompt on the day page; stylesheet count measured | Nothing |
| 5 | BV-HOME3 | Nonprofit and business pages in the 2018 voice, with the guide | Owner has read the English on a screenshot; nine languages; 0 small taps | Owner reading |
| 6 | BV-WARM1 | First moment after the first verified day | New member sees it at 375 px, English and Hebrew | Nothing |
| 7 | BV-TRUST1 to 3 | Home phone blank area, header wordmark, one route to join, shorter Businesses page, trust lines | Per `COUNCIL-2026-12-12.md` section 4 rows | `data/about.json` content; counsel on date-of-birth tick |
| 8 | BV-VOICE1 | `docs/VOICE.md` with sources and a banned-phrase guard | Guard in CI | Nothing |
| 9 | BV-LOOP1 | Level meaning and monthly thank-you card from verified hours, floor of 10 | Shown on made-up data at 375 | BV-VOICE1 |
| 10 | BV-LOGO1, BV-LOGO2 | One master figure with poses; illustrator brief | Contact sheet; owner signs off | Owner sign-off (rule 1 still locks the logo) |
| 11 | BV-PAR0 | Sourced competitor gap table | 3 sources per feature | Nothing |
| 12 | BV-LANG2 | Five more languages (about 26,000 strings, ESTIMATED) | Each at 100 percent | BV-HOME3; Amharic font decision |
| 13 | T2 | Native review of nine languages and Hebrew time order | Reviewer sign-off | Owner names readers |
| 14 | BVA-06.9 to 06.11 remainder | Card chips, signed-in and staff screens, dark at 1280, right to left, Hebrew shift F1 | Per row of section 5 | Nothing |
| 15 | CH4, CH9, CH5, CH10, CH11, CH12, CH2, CH6, CH7, CH8, CH1 | Private chat per `chat-signal-design.md` section 7 | Per its table; CH9, CH11, CH12 Opus high | Items 623, 624, 625, 626, 627 and counsel |

Stacking: slices that touch one hot line (tokens, `parts-v4.css`, the same templates or `locale/`) are stacked, not parallel; prove with `git merge-tree`. Branch `feat/<id>`, own worktree, one push per finished slice, merge on green.

## 8. Open owner decisions

1. BV-DESIGN2: start now, or keep the owner's order (Zimpost, Mekonging first)? Recommended: keep the order.
2. Hero line case: "Amplify Your Altruism" or sentence case (council decision 4)? Recommended: keep the brand rule until the owner says otherwise.
3. Unshipped branch `feat/hero-parallax`: check whether the layered hero already merged through #388 (Conflicts, item 4); keep the branch until the owner approves deletion.
4. Donate in the header (3 of 4 leaders do it): Donate is OFF (legal item 153); owner and counsel.
5. Wording owed: why the date of birth is asked, the consent line, empty-state wording (BVA-06.2), Nonprofits headline (06.5). Counsel for consent: Omer Hanegbi or Omri Siri.
6. Hero caption and photo credit: needs the crowd photo licence answer (legal item 9).
7. Logo redraw and the illustrator's rights terms: owner sign-off; counsel on rights.
8. BV-RETURN (remember last place): first browser storage; changes the "no cookies" line. Owner then counsel.
9. Trust content: `data/about.json` (mission, a named person, an address); independent trust badges only when real.
10. Chat: confirm option F on C (623), disappearing timer days (624), age rule for 16 and 17 (625, counsel), report staff list thresholds, old plain messages (download then delete or leave), wording (627).
11. Does the Find first-result goal count the machine-translation notice in Hebrew (545 against 641 px)?
12. Native readers for nine languages and Hebrew review; Amharic font.
13. Flags: a flag for each future language is the owner's choice (none guessed).
14. A dependency bot and deletion of six stale remote branches (list first): owner yes.
15. Delete or archive the merged old design sessions: show the list first (owner, this merge).

## 9. Source index (all kept; link, do not delete)

Project, working copy: `docs/design-whole-site.md`, `docs/header-design.md`, `docs/map-door-design.md`, `docs/calendar-design.md`, `docs/chat-signal-design.md`, `docs/design/mock/` (7 mock pages, `he/`, `css/`, `img/`), `docs/UX-REVIEW-2026-12-10.md`, `docs/ux-review-2026-12-10/` (before and after pictures of 5 fixes), `docs/AUDIT-2026-12-09.md`, `docs/MASTER-PLAN.md` (design parts), `docs/FINISH-PLAN.md` (wave 3 board), `docs/PLAN.md` (design rows), `docs/HANDOFF.md`, `docs/VISION.md` (section 9), `docs/COUNCIL-2026-12-12.md`, `CLAUDE.md`.

Project, origin/main only (read with `git show origin/main:<path>`): `docs/DESIGN-AUDIT-2026-12-16.md`, `docs/C12-LEADERS-2026-12-15.md`, `docs/HOME-COPY.md`, newer `docs/PLAN.md` and `docs/HANDOFF.md`, `docs/audit-shots-2026-12-16/`. `docs/SCORE-2026-12-14.md` is cited by them and was not read.

Not read for this master (named in the brief by pattern only): `docs/BOARD-2026-12-round1.md` and `round2.md` (design board findings, linked here, content not merged), `docs/SITEMAP.md`, `docs/MOCKUPS.md`, `docs/front-door-options.md`.

Shared, `/Users/zim/Claude Code/`: `reports/design-upgrade-plan-2026-12-18.md` (sections 3, 5c, 6), `reports/design-leaders-2026-12-10.md`, `reports/ui-libraries-lessons-2026-12-17.md`, `docs/DESIGN-CHECKLIST.md`.

Memory (`/Users/zim/.claude/projects/-Users-zim-Claude-Code/memory/`): `design-model-best-designed-sites.md`, `design-brief-and-choiceful-libraries.md`, `design-loop-fresh-critic.md`, `privacy-model-signal-not-social-networks.md`.

Leader pages are listed with their links inside `design-whole-site.md` section 3, `header-design.md` and `UX-REVIEW-2026-12-10.md`; they are not repeated here.
