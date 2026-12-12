# Better Volunteer: whole-site design study (BV-DESIGN1, 2026-12-11)

Design only. This slice changed no shipped template, CSS, Python or translation file. It adds static mock pages
under `docs/design/mock/`, pictures under `docs/design/mock/img/`, and this document. Nothing here is decided for
the owner: wording, legal, donation and consent text are listed in section 9 as owner or counsel items.

Contents: 1 summary, 2 method and caveats, 3 leaders, 4 today's site, 5 design system, 6 page plan,
7 mock measurements, 8 build slices, 9 owner and counsel items, 10 not verified.

## 1. Summary

- The 7 mock pages (home, Find, day, sign-up, signed-in home, Settings, organisation) meet every target in English
  and Hebrew, in light and dark mode: 0 tap targets under 44 px, 0 text under 4.5:1, 0 sideways scroll, at most
  one filled action in the first screen, and 3 to 6 font sizes per page (section 7).
- Today's site already has 0 sideways scroll and 0 contrast failures on 6 of the 7 pages. It misses in three places:
  - 6 to 8 font sizes per page;
  - a few small targets (the day page organisation link is 17 px tall; the organisation phone links are 20 px);
  - pale sky-blue filled buttons that compete with the header Join (two filled buttons on the day page).
- The three most visible changes:
  1. The home page leads with a place search and this week's days.
  2. Day cards carry a date block. Find shows no country row: since the owner's rule of 2026-12-11 (section 5.3) the other country appears only on a map at the bottom of Settings.
  3. One clear filled action per screen, in a darker blue with white text.

## 2. Method and caveats

- Browser: headless Chrome over the DevTools protocol, one at a time, at 375 and 1280 px, light and dark.
  Scripts were kept in scratch; copies are in the shared notes folder for the build sessions (section 10).
- Measured per page:
  - distinct font sizes;
  - visible tap targets (links, buttons, inputs, selects) under 44 px in either direction, inline links inside a
    paragraph included;
  - text whose contrast against its painted background is under 4.5:1. "Unknown" means the background is an
    image or a gradient, so no ratio could be computed;
  - sideways scroll (`scrollWidth` greater than the window);
  - page height;
  - filled buttons in the first 375x667 screen.
- "Filled" means a button whose background differs from what lies under it by at least 3:1 and that is at least
  32 px tall. Today's sky-blue buttons are below 3:1 against the cream page, so the script counts them as not
  filled. Today's primary buttons were therefore counted by eye (section 4.4).
- Today's site was measured on the local sandbox (`config.settings.sandbox`, US and IL instance modes, made-up
  data). The sandbox forces many held switches ON, so a live page with those switches OFF can be shorter.
- Mock pages end in `.htm`, not `.html`: the guard in `scripts/check.py` requires a Django `{#` purpose comment on
  line 1 of every `.html` file. Each mock page starts with its doctype and names itself in its title ("Mock: ...");
each mock stylesheet states its purpose on line 1. They use no inline
  style or script (the same CSP rule as the site) and load the shipped self-hosted fonts from `static/fonts/`.
- Leaders: the Red Cross family (ICRC, IFRC, American Red Cross), Doctors Without Borders (MSF), World Central
  Kitchen (WCK) and Amnesty International. Idealist and Points of Light were used only for volunteer-matching
  patterns.
  - Several leader sites refused the automated browser: redcross.org, icrc.org, doctorswithoutborders.org,
    amnestyusa.org and ifrc.org showed a short block page. Their layout numbers are "unknown"; they are never
    quoted.
  - Text facts came from a plain text read of the pages that answered (section 3).
  - No sign-in, no form was filled, and cookies were declined.
- A pattern counts as "leaders do this" only when at least 3 of the 4 leaders show it. Anything less is labelled
  ESTIMATED.
- The limit of at most 6 font sizes comes from the brief, not from the leaders. The leaders use more: Amnesty 7,
  Idealist 6, WCK 12 to 13, MSF 11 to 16.
- No speed claims are made anywhere in this document.

## 3. Leaders: what was measured and what Better Volunteer takes

Pages read (text): https://www.icrc.org/en , https://www.msf.org/ , https://www.doctorswithoutborders.org ,
https://wck.org/ , https://wck.org/volunteer , https://www.amnesty.org/en/ , https://www.idealist.org/en/volunteer ,
https://www.idealist.org/en/help/how-do-i-search-for-volunteer-opportunities-on-idealist ,
https://engage.pointsoflight.org/ , https://engage.pointsoflight.org/faqs ,
https://apps.apple.com/us/app/emergency-severe-weather-app/id954783878 .
Refused (403) or missing (404), so unknown: redcross.org (home and volunteer pages), redcrossblood.org, ifrc.org,
amnestyusa.org, amnesty.org/en/take-action/, amnesty.org/en/petitions/, wck.org/join-team-wck.

### 3.1 Pattern table

| Leader | Pattern | Measured value | What BV takes | What BV does not take, and why |
|---|---|---|---|---|
| ICRC, MSF/DWB, WCK, Amnesty | Big impact numbers on the home page | 4 of 4 show them (ICRC, MSF, WCK, Amnesty home text) | Verified-hour totals on home and `/impact/`, shown only from the floor of 10 (`apps/measures/rules.py`) | No invented totals: a number shows only when real verified hours reach the floor |
| ICRC, MSF/DWB, WCK (Amnesty position unconfirmed) | Donate in the header, top right | 3 confirmed, Amnesty has "Donate Now" in the menu | Nothing yet | Donate is OFF (`donate_enabled`, legal item 153); placing it is an owner and counsel item (section 9) |
| ICRC, MSF/DWB | Hero photo of real people with a caption and credit | 2 of 4: ESTIMATED | The crowd hero stays (brand rule); the mock adds no caption | A caption and credit need the licence answer (legal item 9) |
| none of the 4 | "Find near me" search on the leader's own home | 0 confirmed: ESTIMATED | Taken from the volunteer-matching benchmarks instead: a place field plus one button on home and Find | The leaders are not matching sites; the benchmark is Idealist and Points of Light |
| WCK, ICRC | Short sign-up, 3 fields or fewer | WCK 3 fields (first, last, email), ICRC 2: ESTIMATED | Email, date of birth, one consent tick, one button (the mock) | The date of birth stays (BVA-16 age rule); why it is asked is owner wording |
| ICRC, WCK | Newsletter sign-up in the footer | 2 of 4: ESTIMATED | Nothing | No new data collection without an owner decision (global rule 9) |
| MSF, Amnesty | Country or regional sites | 2 of 4: ESTIMATED | The Settings switch stays, as a map in the last block of Settings only (owner rule 2 of 2026-12-11, section 5.3); no country row on Find | Nothing new: BV already has two country instances |
| MSF/DWB, Amnesty | Annual report from home or footer | 2 of 4: ESTIMATED | Footer link to `/impact/` | No annual report exists yet |
| WCK | Charity rating badge | 1 of 4: ESTIMATED | Nothing | BV is not a rated charity; no badge to show |
| ICRC, MSF, DWB | Spending split in percent | 3 sites but 2 leaders (MSF and DWB are one family): ESTIMATED | Nothing | BV moves no money (owner ruling of 2026-11-30, item 554) |
| American Red Cross | Own mobile app | 1 of 4 (Emergency app 4.8 from 8.2K ratings): ESTIMATED | Nothing new: the site stays an installable web app | Out of scope for a design slice |
| Idealist (benchmark) | Two-field search with a radius, no account to search | Keyword plus location; radius list 5 to 100 miles | One place field, then chips (This week, Weekend, Within 10 mi); no account to search | A keyword field is left out at first: the chips and tabs cover it; revisit when days are many |
| Points of Light (benchmark) | Password-free email link, valid 15 minutes; location optional | Stated in the FAQ text | Already built: email code and passkey; the mock says "No password. We email you a code." | Nothing |

### 3.2 Leader layout numbers (only pages that answered)

| Page | Width | Font sizes | h1 px | Tap under 44 | Contrast under 4.5 | Height px |
|---|---|---|---|---|---|---|
| msf.org home | 375 / 1280 | 11 / 16 | 30 / 72 | 52 / 115 | 67 / 62 | 7498 / 6392 |
| wck.org home | 375 / 1280 | 13 / 12 | none | 705 / 743 (hidden menu items counted, not comparable) | 0 / 5 | 5004 / unknown |
| wck.org/volunteer | 375 / 1280 | 8 / 8 | 26.6 / 42 | 33 / 37 | unknown | unknown |
| amnesty.org/en | 375 / 1280 | 7 / 7 | 33.7 / 62 | 62 / 62 | 0 / 0 | 8932 / 3758 |
| idealist.org/en/volunteer | 375 / 1280 | 6 / 6 | 36 / 40 | 112 / 136 | 29 / 29 | 10328 / 6349 |
| redcross.org, icrc.org, doctorswithoutborders.org, amnestyusa.org, ifrc.org | both | unknown: refused the automated browser | unknown | unknown | unknown | unknown |

What this shows: no leader meets "0 targets under 44 px". That target and the 6-font limit are Better Volunteer
rules from the brief, not leader practice.

## 4. Today's site (sandbox, main at 316c076f)

### 4.1 English, US mode

| Page | Font sizes 375 / 1280 | Tap under 44 (375 / 1280) | Contrast under 4.5 (unknown) | Height 375 / 1280 px |
|---|---|---|---|---|
| `/en/` | 8 (11.5 to 36 px) / 7 (to 72 px) | 0 / 0 | 0 (2) | 2299 / 1609 |
| `/en/find/` | 8 / 6 | 0 / 0 | 0 (2) | 3929 / 2290 |
| `/en/opportunities/` | 6 / 4 | 6 (map zoom buttons 29x29) | unknown | 5010 / 3718 |
| `/en/opportunities/12/` (day) | 6 / 5 | 1 (organisation link 17 px tall) | 0 (5) | 1778 / 1561 |
| `/en/join/` | 6 / 4 | 0 / 0 | 0 | 1697 / 1435 |
| `/en/home/` (signed in) | 6 / 5 | 0 / 2 (mini calendar 36x44) | 1: "25%" #9e72dd on #f4efe7, 3.11:1 | 4106 / 2449 |
| `/en/settings/` | 6 / 4 | 0 / 0 | 0 | 2664 / 2297 |
| `/en/o/harvest-table-food-bank/` | 6 / 5 | 5 (phone links 20 px tall) | 0 (3) | 4208 / 3345 |
| `/en/profile/` | 7 / 6 | 10 | 3 | 6609 / 5832 |
| `/en/rewards/` | 9 / 7 | unknown | 0 (12) | 13820 / 6380 |
| `/en/levels/` | unknown | unknown | unknown | 5017 / 2259 |
| `/en/calendar/` | unknown | 51 at 1280 (day numbers 32 px tall) | unknown | unknown |
| `/en/settings/privacy/` | 7 / 5 | 9 | unknown | unknown |
| `/en/perks/` | unknown | 6 (map zoom buttons) | unknown | unknown |
| `/en/hours/` | unknown | unknown | unknown | 28887 / 10458 |
| `/en/professional/` | 9 / 7 | unknown | unknown | unknown |
| `/en/notices/` | 8 / 6 | unknown | unknown | unknown |

Sideways scroll: 0 on every page measured. BVA-04 (tap audit, PR 336) is shipped; the targets above are on pages
outside its list of 15 or are inline links.

### 4.2 Hebrew, IL mode (right to left)

| Page | Font sizes 375 / 1280 | Tap under 44 | Contrast under 4.5 (unknown) | Height 375 / 1280 px |
|---|---|---|---|---|
| `/he/` | 8 / 7 | 0 | 0 (2) | 2162 / 1609 |
| `/he/find/` | 8 / 6 | 0 | 0 (2) | 2499 / 1692 |
| `/he/join/` | 6 / 4 | 1 | 0 | 1555 / 1435 |
| `/he/opportunities/` | 6 / 4 | 6 | 0 (3) | 3145 / 2316 |
| `/he/home/` (signed in) | 6 / 5 | 0 / 2 | 1 | 4007 / 2425 |
| `/he/settings/` (signed in) | 6 / 4 | 0 | 0 | 2596 / 2272 |

Sideways scroll measured 0. Seen in the pictures, cause not checked:
- At 375 the header area shows as an empty band at the top.
- At 1280 the whole page is drawn about 300 px to the right, with an empty strip on the left and content cut off
  on the right. The page itself measured 0 sideways scroll.
- The same tool drew the Hebrew mock pages correctly.

This may be a capture artifact (sticky header plus right to left) or a real bug. It is follow-up item F1
(section 8) and the IL layout pictures are not trusted.

### 4.3 Dark mode, English at 375

| Page | Font sizes | Tap under 44 | Contrast under 4.5 (unknown) |
|---|---|---|---|
| `/en/` | 8 | 0 | 0 (2) |
| `/en/find/` | 8 | 0 | 0 (2) |
| day | 6 | 1 | 0 (5) |
| `/en/join/` | 6 | 0 | 0 |
| organisation | 6 | 5 | 0 (3) |
| `/en/home/` | 6 | 0 | 1 |
| `/en/settings/` | 6 | 0 | 0 |

### 4.4 First screen at 375x667, and filled buttons counted by eye

| Page | What is in the first screen | Filled buttons |
|---|---|---|
| home | Hero text and about 1.5 track cards | 1 (header Join) |
| Find | Title, tabs, the Where form | 1 (header Join) plus the active tab; "Show results" just below the fold |
| day | Title, date, "Log in to join", start of the details | 2, competing (header Join and "Log in to join") |
| sign-up | Title, email, date of birth | 1 (header Join); the page's own submit is below the fold |
| signed-in home | Profile card, level, "Find a volunteer day", Now | 1 ("Find a volunteer day") |
| Settings | Account, name, Save, Country (today's page; the new look moves the country to a map in the last block) | 1 (Save) |
| organisation | Name and About; no photo, no Follow | 1 (header Join in cape red); no page action |

## 5. Design system (as built in the mock, `docs/design/mock/css/`)

### 5.1 Tokens (`docs/design/mock/css/tokens.css`)

- Type, six sizes:
  - at 375 px: t-1 14, t-2 16, t-3 18, t-4 20, t-5 24, t-6 30 px;
  - at 900 px and wider: t-4 22, t-5 32, t-6 44 px;
  - line heights 1.5 for text and 1.2 for headings.
- Fonts: Inter and Noto Sans Hebrew, the same self-hosted files as the site. Both were confirmed loaded on every
  mock page.
- Spacing: s-1 to s-8 = 4, 8, 12, 16, 24, 32, 48, 72 px.
- Radius: r-1 8, r-2 12, r-3 16 px, and pill.
- Sizes: `--tap` 48 px (44 px is the floor), header bar 60 px, content width 72rem.
- Colour roles, as light / dark pairs through `light-dark()`:

| Role | Light | Dark | Use |
|---|---|---|---|
| `--bg`, `--surface`, `--surface-2` | cream page, white card, tinted card | dark page, raised card | backgrounds |
| `--text`, `--text-2` | ink, ink at 7:1 | light, light at 7:1 | text and secondary text |
| `--line`, `--line-strong` | hairline; 3:1 border for controls | same roles | borders |
| `--primary`, `--on-primary` | oklch(0.47 0.14 250) with white | oklch(0.8 0.1 241) with ink | the one filled action of a screen |
| `--tint`, `--on-tint` | pale sky with ink | dark sky with light | selected chip, header Join, date block |
| `--link`, `--focus` | deep blue | light blue | links, the focus ring |
| `--good`, `--warn` and their tints | green, brick | same roles | places left, few places left |
| `--ink-panel`, `--on-ink-panel` | oklch(0.2 0.04 258), dark in both themes | same | home hero panel (an always-dark region) |
| `--accent`, `--accent-text` | brand sky | brand sky | decoration only (rules, icons) |

Mapping to the shipped track tokens (TR1), measured and shipped by BV-UI1 (2026-12-11). The proposal below held
without a change to any value:
- `--primary` maps to `--accent-text` of the page's track:
  - volunteer: `--c-sky-deep`;
  - nonprofit: `--c-cape`;
  - business: the dark gold `--track-business-text`.
- `--on-primary` is white in light mode.
- `--tint` maps to `--accent` at low strength.

Measured on the shipped tokens (`apps/core/tests/test_tokens.py`, `--on-primary` on `--primary`; each is also above
the 7:1 reading bar):

| Track | Light | Dark |
|---|---|---|
| volunteer | 8.45:1 | 12.61:1 |
| nonprofit | 8.22:1 | 9.10:1 |
| business | 9.41:1 | 11.61:1 |

Shipped as: `--primary` is `--track-<track>-text` (set again in each track rule, because a custom property is computed
where it is declared); `--on-primary` is white in light and the dark theme's ink in dark; `--tint` is the page's
`--accent` at 14% over `--surface` (`color-mix`); `--ink-panel` and `--on-ink-panel` are constants (17.1:1). The
shipped names differ from the mock's: the site keeps `--text-muted` and `--border` (the mock's `--text-2` and
`--line`), and the type scale is `--t-1` to `--t-6`, the radius `--r-1` to `--r-3`, `--tap` 48 px.
BV-UI1 measures the contrast of each pair with `apps/core/tests/test_tokens.py` before anything else uses them.
The ink panel joins the shared always-dark rule in `tokens.css` (project rule), never its own `color-scheme`.

### 5.2 Parts (`docs/design/mock/css/parts.css`, `parts-2.css`)

| Part | What it is |
|---|---|
| Buttons | Primary (filled), secondary (3:1 outline), tinted, block; 48 px tall |
| Field | Label above the input, 48 px input, hint below |
| Chip row | A horizontal scroller: its sideways scroll is inside the row, never the page |
| Country row | Dropped by owner rule 2 of 2026-12-11 (see 5.3). Settings ends with a country map block instead |
| Day card | Date block (weekday, day, month), title, organisation, time, place, places-left chip |
| Fact list | An icon with a bold label and a value (When, Where, Who can come, Bring, How your hours are confirmed) |
| Summary card | Date and time, places left with a bar, people going, the one filled action, then secondary actions |
| List row | Settings row: label, value, chevron; 56 px tall; a danger row in brick |
| Empty state | Icon, one line, one secondary action |
| Progress card | Big number, label, bar, the next step, then actions |
| Org head | Banner, logo, name, one line, tags, Follow (filled) and Share in a short row |
| Header (BV-HDR1, kept) | Logo (unchanged), menu at 1280, Log in (outline), Join (tinted), flag language button, gear Settings |
| Bottom bar at 375 | Home, Find, Calendar, Log in or the member's avatar |
| Footer | Two columns of links, the other language, the country |

### 5.3 Constraints kept

- Strict CSP: no inline style or script.
- The BV-HDR1 header stays.
- Logical properties only, so right-to-left pages need no separate CSS. The Hebrew mocks use the same files with
  `dir="rtl"`.
- Tap targets of 44 px or more, contrast of 4.5:1 or more, the 6-font limit, one filled action per screen.
- The logo, the crowd hero and "Amplify Your Altruism" stay (brand rule).
- Owner rule 1, 2026-12-11, owner's words: "just dont change the logo or the crowd background". The logo files and
  markup (`_header.html`, `brand_mark`) and the crowd hero image with its blue wash and the way the page draws it
  (`hero-crowd-*.webp`, `home.html`, its hero CSS) stay exactly as they are on every page. No slice below may edit
  them. Check of the mock pages against this rule (BV-UI1, 2026-12-11):
  - Logo: every mock page draws the shipped `logo-interim-68.webp`, unchanged and at 40 px: kept.
  - Crowd hero: `home.htm` and `he/home.htm` ALTER it. The mock cuts the photo to a 150 px strip (440 px beside the
    text at 1280) and puts the headline on a solid `--ink-panel`, where the shipped hero is the full background with
    the blue wash and the text on it. This is superseded by the rule: BV-UI4 keeps the shipped hero as it is. The
    `--ink-panel` role is therefore not used for the home hero; it stays for other text panels over photos. The
    home mock pictures (`mock-home-*`, `pair-home-375`) show the superseded hero and are outdated for that region.
  - The other mocks (Find, day, sign-up, signed-in home, Settings, organisation) show neither the crowd nor a
    changed logo: kept.
- Owner rule 2, 2026-12-11, owner's words: "there should be no place where the user can see israel on the usa site
  and no usa on the israel site, they shouldnt have to select the usa it should be that the map in settings but only
  at the bottom of settings". So: no country row or chip pair on Find or anywhere else; a visitor sees only their own
  country's days; the other country appears only on a map that is the last block of Settings. BV-CTRY1 built this on the real templates (merged as PR 349: the map block `core/_settings_map.html`,
  `settings.html`, `settings_visitor.html`, `events/list.html`, `rewards/perks.html`); the mock Find and Settings pages were corrected to match. Their pictures
  (`mock-find-*`, `mock-settings-*`, `pair-find-375`, `pair-settings-375`) were made before the correction and are
  OUTDATED (not regenerated in BV-UI1: they need the scratch capture scripts and a quiet machine).

## 6. Page plan

| Page | Leader or benchmark pattern | Audit row it closes | Row shipped? |
|---|---|---|---|
| Home | Place search first (Idealist, Points of Light); impact numbers (4 of 4 leaders); one Log in | BVA-06.7 (Log in 3 times on home, at most one above the fold); BVA-06.3 and 06.9 wait for live days | No |
| Find (list and map) | Two-field search, radius chips (Idealist); no account to search | BVA-06.1 (Opportunities empty-state button onto the first screen) | No |
| Day | One clear action; details as a fact list | none listed; fixes the 17 px organisation link | n/a |
| Sign-up | Short form, password-free (WCK, ICRC, Points of Light) | BVA-06.8 (checkbox alignment, placeholder, "Email me a code" line) | No |
| Signed-in home | Big number first (impact numbers pattern) | fixes the 3.11:1 "25%" text and the 36 px mini calendar | n/a |
| Settings | Grouped list rows | none | n/a |
| Organisation | Banner, logo, Follow; facts card | fixes the 20 px phone links | n/a |
| All pages | One left edge at 1280 | BVA-06.10 | No |
| Levels | Shorter page | BVA-06.4 (4,947 px at 375, target under 3,000) | No |
| Staff review | Wider card | BVA-06.6 (224 px wide, target at least 340) | No |
| All pages | Dark, organisation, staff and right-to-left review | BVA-06.11 | No |
| Small targets | Tap audit | BVA-04 | Yes (PR 336) |
| Safe area, BR9 leftovers | iPhone insets | BVA-05 | Yes (PR 338) |

The BVA-06 review itself shipped as PR 343. None of its 06.x rows has shipped (checked on origin/main at 316c076f,
2026-12-11). Rows BVA-06.2 and 06.5 are wording rows and go to the owner (section 9).

## 7. Mock measurements (final run, 2026-12-11)

Mock pages: `docs/design/mock/<page>.htm` (English), `docs/design/mock/he/<page>.htm` (Hebrew).

| Page | Font sizes (EN 375 / 1280) | Tap under 44 | Contrast under 4.5 (unknown) | Sideways | Filled in first screen | Height EN 375 / 1280 / HE 375 px |
|---|---|---|---|---|---|---|
| home | 6 / 6 | 0 | 0 (0) | 0 | 1 | 2550 / 1659 / 2449 |
| Find | 5 / 5 | 0 | 0 (0) | 0 | 1 | 2149 / 1826 / 2074 |
| day | 4 / 4 | 0 | 0 (0) | 0 | 1 | 2002 / 1589 / 1912 |
| sign-up | 3 / 4 | 0 | 0 (0) | 0 | 1 | 1235 / 1040 / 1214 |
| signed-in home | 6 / 6 | 0 | 0 (0) | 0 | 1 | 1744 / 997 / 1690 |
| Settings | 4 / 4 | 0 | 0 (0) | 0 | 0 (no single main action; Log out is secondary) | 1684 / 1501 / 1663 |
| organisation | 5 / 5 | 0 | 0 (0) | 0 | 1 | 2026 / 1377 / 1924 |

- All 21 rows (7 pages: English at 375 and 1280, Hebrew at 375) meet the targets.
- Dark mode, English and Hebrew: 0 contrast failures and 0 sideways scroll on all 14 rows.
- Inter and Noto Sans Hebrew loaded on every page.

### 7.1 Today against new (English, 375 px)

| Page | Font sizes today / new | Tap under 44 today / new | Contrast fails today / new | Filled in first screen today / new | Height today / new |
|---|---|---|---|---|---|
| home | 8 / 6 | 0 / 0 | 0 / 0 | 1 / 1 | 2299 / 2550 |
| Find | 8 / 5 | 0 / 0 | 0 / 0 | 1 / 1 | 3929 / 2149 |
| day | 6 / 4 | 1 / 0 | 0 / 0 | 2 / 1 | 1778 / 2002 |
| sign-up | 6 / 3 | 0 / 0 | 0 / 0 | 1 (submit below the fold) / 1 (submit in the fold) | 1697 / 1235 |
| signed-in home | 6 / 6 | 0 / 0 | 1 / 0 | 1 / 1 | 4106 / 1744 |
| Settings | 6 / 4 | 0 / 0 | 0 / 0 | 1 / 0 | 2664 / 1684 |
| organisation | 6 / 5 | 5 / 0 | 0 / 0 | 1 (header only) / 1 (Follow) | 4208 / 2026 |

Today's heights come from the sandbox with held switches ON, and the mocks hold less content. A height difference
is not a like-for-like comparison. The home mock is taller because it adds this week's day cards.

Pictures, today on the left and new on the right, 375 px:
- `docs/design/mock/img/pair-home-375.png`
- `docs/design/mock/img/pair-find-375.png`
- `docs/design/mock/img/pair-day-375.png`
- `docs/design/mock/img/pair-join-375.png`
- `docs/design/mock/img/pair-member-375.png`
- `docs/design/mock/img/pair-settings-375.png`
- `docs/design/mock/img/pair-org-375.png`

First-screen pictures of each mock are in the same folder: `mock-<page>-en-375.png`, `mock-<page>-en-1280.png`
and `mock-<page>-he-375.png`.

## 8. Build slices (one Sonnet session each, medium effort)

Order and stacking:
- BV-UI1 goes first: it is the only slice that touches `static/css/tokens.css`.
- BV-UI2 is stacked on BV-UI1: it owns the shared part files.
- Two pairs share files and are stacked: BV-UI3 then BV-UI5 (both edit `apps/events/` templates and
  `apps/events/locale/`), and BV-UI6 then BV-UI8 (both edit `apps/accounts/` templates and `apps/accounts/locale/`).
- After BV-UI2 has merged, these four lines may run in parallel, each only when `git merge-tree` shows no conflict:
  BV-UI3 then BV-UI5; BV-UI6 then BV-UI8; BV-UI4; BV-UI7; BV-UI9.
- BV-UI10 comes last.
- No slice edits a logo file or the crowd hero image (owner rule 1, section 5.3), and the slices that edit
  `_header.html` or `home.html` leave the logo and hero markup as it is.
- BV-UI3 and BV-UI8 start from `main` after BV-CTRY1 (owner rule 2, PR 349, merged): it changed `events/list.html`,
  `_settings_menu.html` and `settings.html`.

Every slice must:
- keep `apps/core/tests/test_tokens.py`, `test_legacy_colours.py`, `test_tracks.py` and the always-dark rule green;
- use logical properties only;
- run `scripts/check.py`;
- prove its number with `scripts/shot.py` at 375 and 1280 px, in English and Hebrew.

| Slice | What | Files | Done when (number) |
|---|---|---|---|
| BV-UI1 | Tokens: six-step type scale, spacing, radius, `--tap`, the `--primary`, `--tint` and `--ink-panel` roles mapped to the TR1 tracks; add the measuring script from this study as `scripts/ui_measure.py` | `static/css/tokens.css`, `apps/core/tests/test_tokens.py`, `scripts/ui_measure.py`, styleguide template | 6 new contrast pairs (`--on-primary` on `--primary` for 3 tracks, light and dark) each at least 4.5:1 in `test_tokens.py`; existing token tests green |
| BV-UI2 | Shared parts: buttons (one filled primary), day card with date block, chips, fact list, list row, empty state; header Join becomes tinted (the logo markup in `_header.html` stays untouched, owner rule 1) | `static/css/components.css`, `static/css/parts.css`, `apps/core/static/core/shell.css`, `apps/core/templates/core/_header.html`, styleguide | `/en/styleguide/` shows every part; 0 targets under 44 and 0 text under 4.5:1 on it at 375 (`ui_measure.py`) |
| BV-UI3 | Find list and map: compact search, chips, date-block cards (no country row: owner rule 2; BV-CTRY1 has merged and already changed `events/list.html`); empty-state button in the first screen (BVA-06.1) | `apps/nearme/templates/find/*.html`, `apps/nearme/static/find/find.css`, `apps/events/templates/events/list.html`, `apps/nearme/locale/` | `/en/find/` at 375: at most 6 font sizes (today 8), 1 filled button in the first screen; the Opportunities empty-state button above y 667 (today y 710) |
| BV-UI4 | Home (the crowd hero, its wash and the logo stay as shipped, owner rule 1; only the blocks below the hero and the search change): place search first, one Log in above the fold (BVA-06.7); this week's days only when live days exist (06.3, 06.9 stay waiting) | `apps/pages/templates/pages/home.html`, `_how.html`, `apps/pages/static/pages/home.css`, `apps/pages/locale/` | `/en/` at 375: Log in at most once in the first screen (today 3 on the page), at most 6 font sizes (today 8) |
| BV-UI5 | Day page: summary card with one filled action, fact list, 44 px organisation link | `apps/events/templates/events/detail.html`, `_day.html`, `apps/events/static/events/events.css`, `apps/events/locale/` | day page at 375: filled buttons in the first screen 1 (today 2), targets under 44 = 0 (today 1) |
| BV-UI6 | Sign-up: form card, submit in the first screen, passkey as secondary, layout for BVA-06.8; wording waits for section 9 | `apps/accounts/templates/accounts/join.html`, `static/css/forms.css`, `apps/accounts/locale/` | `/en/join/` at 375: "Email me a code" above y 667 (today below the fold), at most 4 font sizes (today 6) |
| BV-UI7 | Signed-in home: hours card, next day, quests, empty "from your nonprofits" | `apps/home/templates/home/*.html`, `apps/home/static/home/home.css`, `apps/home/locale/` | `/en/home/` at 375: 0 text under 4.5:1 (today 1, the "25%" at 3.11:1); at 1280: 0 targets under 44 (today 2) |
| BV-UI8 | Settings as grouped list rows; the country map stays the last block (owner rule 2, built by BV-CTRY1) | `apps/accounts/templates/accounts/settings.html`, `apps/core/templates/core/_settings_menu.html`, `apps/accounts/locale/` | `/en/settings/` at 375: at most 4 font sizes (today 6), height under 2,000 px (today 2,664) |
| BV-UI9 | Organisation page: banner, logo, Follow and Share, facts card, date-block days | `apps/orgs/templates/orgs/page.html`, `_rich.html`, `apps/orgs/static/orgs/orgs.css`, `rich.css`, `apps/orgs/locale/` | org page at 375: 0 targets under 44 (today 5), 1 filled page action in the first screen (today 0) |
| BV-UI10 | One left edge at 1280 (BVA-06.10), Levels under 3,000 px (06.4), staff review card at least 340 px (06.6), dark, staff and right-to-left review (06.11), and follow-up F1 | `apps/core/static/core/shell.css`, `apps/levels/templates/levels/ladder.html`, `apps/orgs/static/orgs/review.css` | Levels at 375 under 3,000 px (today 4,947); review card at least 340 px wide (today 224); page heads share one left edge at 1280 (0 px spread) |

The owner approved the look on 2026-12-11 ("Yes, build it", OWNER DESK BV-OWN-DESIGN, item 7 of section 9).

Shipped: BV-UI1 (2026-12-11).
- `static/css/tokens.css` gained `--t-1` to `--t-6` (wider from 900 px), `--r-1` to `--r-3`, `--tap`, `--primary`,
  `--on-primary`, `--tint`, `--ink-panel` and `--on-ink-panel`. The spacing steps `--s-1` to `--s-8` already existed
  with the same values. Every older name still works; nothing reads the new ones yet.
- `apps/core/tests/test_tokens.py`: the 6 new pairs (`--on-primary` on `--primary`, 3 tracks, light and dark) measure
  8.22 to 12.61:1, all above 4.5:1 (section 5.1).
- `scripts/ui_measure.py` is the measuring script of section 2 (375 and 1280 px, `--langs en,he`, `--signin`).
- `/en/styleguide/` shows the new tokens in a "Design system v4 tokens" section.
- Before and after pictures of home, Find, a day, sign-up and Settings at 375 and 1280 px (Hebrew at 375 too), on the
  local sandbox: no element moved by more than 1 px and no pixel changed; the logo and the home hero are identical.

Baseline for the later slices to beat (sandbox, `ui_measure.py`, light mode, 2026-12-11; sandbox switches ON):

| Page | Font sizes 375 / 1280 | Targets under 44 px, 375 / 1280 | Text under 4.5:1 | Sideways | Height 375 / 1280 |
|---|---|---|---|---|---|
| home (signed out) | 8 / 7 | 0 / 0 | 0 | 0 | 2,343 / 1,653 |
| Find | 8 / 6 | 0 / 0 | 0 | 0 | 3,973 / 2,334 |
| day | 6 / 5 | 1 / 1 | 0 | 0 | 1,872 / 1,605 |
| sign-up | 6 / 4 | 0 / 0 | 0 | 0 | 1,741 / 1,479 |
| Levels | 6 / 4 | 0 / 0 | 0 | 0 | 5,061 / 2,303 |
| Settings (signed in) | 6 / 4 | 0 / 0 | 0 | 0 | 2,752 / 2,385 |
| signed-in home | 6 / 5 | 0 / 2 | 1 | 0 | 4,150 / 2,493 |

Hebrew gives the same counts, with one extra small target on sign-up. "Filled in the first screen" reads 0 on every
page, as in section 2 (today's sky-blue buttons are under 3:1). The sandbox heights differ a little from section 4
(Settings 2,752 against 2,664), because the sandbox world was seeded again.

Follow-up F1: check the Hebrew IL pictures at 1280, where the page is drawn shifted about 300 px (section 4.2).
Run it with a second capture method before calling it a bug. It belongs to BV-UI10.

## 9. Owner and counsel items (not decided here)

Each item goes to the owner. Legal, consent and donation items go to counsel (Omer Hanegbi or Omri Siri).

1. Sign-up: the line that says why the date of birth is asked. The mock shows "[Why we ask: wording is an owner
   item]".
2. Sign-up: the consent line next to the tick. Counsel item; the mock shows a placeholder.
3. Donate in the header: 3 of 4 leaders do it. Donate is OFF (legal item 153). Whether and where to show it is an
   owner and counsel item.
4. Empty-state wording (BVA-06.2) and the Nonprofits headline (BVA-06.5): owner wording.
5. Hebrew: native review of every mock line before any of it ships. The Hebrew time ranges read "12:00 - 9:00"
   visually in right-to-left text; a native reviewer decides the order.
6. Hero caption and photo credit: needs the crowd photo licence answer (legal item 9).
7. The look itself: "Yes, build it" / "Change something: say what" / "You decide" (OWNER DESK, BV-OWN-DESIGN).

## 10. Not verified

- The mocks are static pages with sample data. Real pages with long names, many days or no days were not shown.
- The leader sites that refused the automated browser (redcross.org, icrc.org, doctorswithoutborders.org,
  amnestyusa.org, ifrc.org) have no layout numbers.
- The 1280 Hebrew mocks were not pictured (the brief asks for Hebrew at 375 only).
- The TR1 mapping in section 5.1 is now measured (BV-UI1); it is still not drawn on a real page, because nothing reads the new tokens yet.
- Today's numbers are from the sandbox, not from the live site; held switches were ON.
- The IL picture shift (section 4.2) is not explained.
- The measuring, pair and sheet scripts were scratch files. Copies for BV-UI1 are in the shared notes folder of
  this session group, `bv-design1-scripts/`.
