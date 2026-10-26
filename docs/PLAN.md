# Better Volunteer — plan

## Interview answers (verbatim, 2026-10-12)
- Market: "hebrew and english and many other languages but the app is for the world but for israel and the usa to start"
- First release: "everything"; later: "I want to build the actually site that tracks the hours and uses location to do it and verifies the hours and rates and all of it and more features and connects people you may have met volunteering and all of it with all the features but with a 2026 upgrade"
- Languages: "I also want to make sure that it is translated into many languages like russian, spanish and other popular languages"
- Stack: "1 [Django] but free to start we need this as an mvp and proof of concept and if we need to pay we will but for now with no users we don't want expenses unless we need them"
- Logo: "1 and 2" (faithful vector redraw plus a 3D hero)
- Build style: "make sure to build it in small pieces that we can edit easily without you having to read the entire project every time we want to make a change"; "i want to make sure that this is built in a way that when we edit it doesn't use too many tokens"
- Ratings: "1 and 3" (consent-based endorsements plus private coordinator ratings)
- Crowd image origin: "1 and 3" (a stock site; licence unknown)
- Hebrew name: "in hebrew it is adeph l'hitnadev but that in hebrew that means better volunteer" (עדיף להתנדב)
- Site architecture: "There are three kinds of users / members, nonprofits, business / the landing page lets you choose which of the three you are and then the log in and the profit and all that and volunteer opprotunties near you and the calendar and all of / need to get the users to where they want to go as fast as possible in the best possible way"
- Accounts: "One account, many roles" · Volunteer door: "Opportunities near them" (no account needed to look) · Pilot invitations (2026-10-13): "Wait for Stay in touch (B3)"

## Goals and non-goals
- Goals: verified hours (location, QR, organizer); 30 levels and a member card; rewards funded by businesses; passport profile; ratings and endorsements; people you may have met; community feed; 10 languages; US$0 hosting until there are users.
- Not in v1: private messaging; video uploads (links only); cash payments or donations; app-store apps (v1 is a PWA); background location tracking.

## Architecture decisions (one-line reasons)
- Django 6 + Python 3.13 (uv): conventions give every change a known small home; secure defaults; admin back office; built-in i18n and right-to-left.
- Server-rendered templates + htmx when needed: no Node or build step; real link previews and search indexing.
- One folder per feature, 300-line files, generated `docs/MAP.md`: later edits read few files (token cost).
- gettext catalogues per feature, compiled by polib: no GNU gettext on this Mac; changed English text marks its translations stale automatically.
- The kickoff template's asset-manifest check is dropped: WhiteNoise's hashed static manifest derives cache-busting.
- SQLite locally, PostgreSQL in CI and production: zero local setup; CI catches database differences.
- Location: checked at check-in and check-out against a geofence; raw coordinates discarded; no background tracking.
- Hosting at US$0: Cloud Run (europe-west1, scale to zero, max 2), Neon Free, Resend Free, Cloudflare R2 Free, GitHub Actions with OIDC (no stored keys), Cloudflare DNS (registrar stays Namecheap; decided 2026-10-14). Pay only when a measured limit is reached.
- One account per person; nonprofits and businesses are organisations that people run: one login for everything, and every verified hour names the coordinator who approved it.
- Navigation context comes from the URL (visitor, member, or `/o/<org>/manage/`): no hidden state, so links, bookmarks and the back button always work.
- Browse first: opportunities near you need no account; joining a volunteer day asks for one (fastest route to value; works while accounts are invite-only).
- `docs/SITEMAP.md` is the page contract; `apps/core/nav.py` shows an item once its URL name exists, so later slices never edit navigation.
- AI assist (slice E5) stays off behind a switch and a monthly budget cap until there are users.

## Data sources
- Incentive ladder and sponsorship plans: the founder's 2022 workbooks (they stay on the Desktop, never in this repository).
- US nonprofits (C3, checked 2026-10-24): IRS Publication 78 data, https://apps.irs.gov/pub/epostcard/data-download-pub78.zip (page: https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads). One 30 MB zip with one pipe-delimited text file (EIN|name|city|state|country|deductibility code), 1,428,504 lines, 1,255,081 with code PC (public charity, the only ones loaded); posted 2026-10-13, refreshed monthly. Fields used: EIN, name, city, state and the code. The EO BMF extracts (https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf: `eo_<state>.csv`, 1,975,975 records, with status, subsection and foundation codes) are about 50 files and are not used: Publication 78 already lists only organizations eligible for deductible gifts. Terms: the IRS pages state no licence or use restriction (a US federal publication, generally not under copyright, 17 U.S.C. 105): legal item 10. Not used, on purpose: GuideStar/Candid data or API (licence limits it to evaluating donation recipients and forbids redistribution) and the ProPublica API (non-commercial licence).
- Israeli nonprofits (C3, checked 2026-10-24): Registrar of Amutot, dataset `moj-amutot` on data.gov.il (Ministry of Justice), resource id `be5b7935-3922-45d4-9638-08871b17ec95`, CKAN `datastore_search` API (no key; 32,000 rows a page), 75,971 rows, updated weekly. Columns used: `מספר עמותה` (number), `שם עמותה בעברית`, `שם עמותה באנגלית`, `סטטוס עמותה` (status: `רשומה`, `פעילה` and `החייאה` count as active, the other 14 values as not active), `כתובת - ישוב` (city). The register writes a double quote and a comma as `~`; the loader repairs names. Licence: the dataset says "Other (Open)" with no text of its own, so the general data.gov.il licence applies (https://data.gov.il/he/terms-of-use, updated 2025-08-30): worldwide, royalty-free, commercial use allowed, API use allowed; state the source; no misleading use, no use that harms privacy (including by cross-referencing), no suggestion of state endorsement. The adapter is on; `BV_REGISTRY_COUNTRIES=US` switches it off; legal item 10 asks to confirm this reading.
- Value of a volunteer hour (US): Independent Sector, https://independentsector.org/research/value-of-volunteer-time/
- Map tiles: OpenFreeMap (no key), with a list fallback. Globe texture: NASA Blue Marble (public domain).

## Design tokens (initial; B2 measures and refines)
Teal #4ECAC2 (accent), pink #C94E8E, blue #2A78CA, near-black #141414, coral #E07B6E, navy #2C3A4F, sand #DCC08B; logo colours sampled in B1. Light and dark themes; contrast at least 4.5:1.

## Slice roadmap
One slice per session. Done = observable on screen at 375 px and 1280 px, plus tests and guards. Verify with `check.py`, `pytest`, `ruff` and `shot.py`.

| # | Goal | Main files | Done when |
|---|---|---|---|
| A1 | Running skeleton: shell, 10 languages + RTL, tokens, home v0, health, security headers, guards, CI | config/, apps/core, apps/accounts, apps/pages, static/css, scripts/ | home renders in en, he, ar, ru, es; tests and guards pass |
| A2 | US$0 deploy: Dockerfile, Cloud Run, Neon, Secret Manager, OIDC deploy (needs the cloud accounts; otherwise continue with C1) | Dockerfile, .github/workflows/, docs/OPS.md | live on its run.app URL; `check --deploy` clean |
| A3 | Site architecture: `docs/SITEMAP.md`, navigation per context, landing with three doors, nonprofit and business pages, opportunities page (empty state) | docs/SITEMAP.md, apps/core, apps/pages, apps/events | each door reaches its page at 375 px and 1280 px; navigation shows only built pages |
| C1 | Accounts: passkeys, email codes, settings, 18+ gate, invite-only, export and delete; join keeps the door (`?as=`); `/` opens the start page; member home | apps/accounts, apps/home | sign-up to sign-out works; a signed-in `/` opens the start page |
| C2 | Organisations: nonprofit and business pages, roles, admin approval; manage views set `request.org` | apps/orgs | an approved organisation page is visible |
| C3 | Registry lookups (US EIN; Israeli amutot), shown to the admin reviewer; never auto-approves | apps/orgs/registry | a known number shows the official name and city for the registrant to confirm |
| C4 | Volunteer days: venue pin, geofence, calendar, sign-ups, ICS, causes, JobPosting markup | apps/events, data/causes.json | created, joined, shown on the calendar |
| C5 | Nearby map and list with filters | apps/events | map and list agree; the list works without the map |
| C6 | Hours: manual log, verification queue (pending, overdue), integrity rules, audit | apps/hours | verified hours update the totals |
| C7 | Location check-in and check-out, rotating QR, auto-verification, risk flags | apps/checkin | inside the radius verifies; outside goes to review |
| C8 | Ratings: private coordinator ratings, consent-based endorsements, volunteer feedback | apps/ratings | an endorsement is public only after acceptance |
| C9 | 30 fruit levels (Apple at 8 verified hours to Star fruit at 2080), member card, business verify page | apps/levels, data/levels.json | the level rises; an expired card is rejected |
| C10 | Passport page per the mock-up, visibility, impact value, share card, LinkedIn "Add to profile" | apps/profiles | visibility holds; the link preview renders |
| C11 | Verifiable service record (VC 2.0, printable, verify page) | apps/credentials | a tampered record fails verification |
| C12 | People you may have met (opt-in), follow, community, invite a friend | apps/social | a suggestion appears after a shared event |
| T1 | Translation sweep 1 (he, ar, ru, es), untranslated strings only | apps/*/locale | zero untranslated strings in the four |
| B1 | Logo vector redraw and variants | static/brand | founder approves side by side |
| B2 | Design system v1: measured fonts for every script, components, styleguide | static/css, apps/core | all scripts render; contrast reported |
| B3 | Public pages: cleared hero, polish of the A3 audience pages, levels, plans, story, team, Stay in touch | apps/pages, apps/contact | founder approves the hero; confirmation email arrives |
| B4 | Domain cutover: bettervolunteer.org main (Cloud Run domain mapping, Preview, accepted for the invitation-only pilot; load balancer before public launch), .com and www redirect to it with Cloudflare rules; .com MX and SPF untouched | docs/GO-LIVE.md, docs/OPS.md | HTTPS 200 with headers; MX unchanged |
| — | Private pilot: 2–3 nonprofits and 2–3 businesses per country | — | real hours verified by location |
| D1 | Sponsorship plans, business dashboard, post quotas, "Amplified by" rotation | apps/sponsors, data/plans.json | plan chosen; logo rotates |
| D2 | Rewards page: donating your benefits back into the system is its first option (founder, 2026-10-24); discounts by level, redemption by card scan, business stats | apps/rewards | the redemption is counted |
| D3 | Vouchers for levels 6–30: claim, show, redeem once, expiry | apps/rewards | a second redemption is rejected |
| D4 | Donate rewards; co-sponsored gifts | apps/rewards | a voucher is donated to a nonprofit |
| D5 | Business teams; sponsor an event | apps/teams | staff hours roll up |
| D6 | Perks near me; Google Wallet member pass | apps/rewards | the pass saves on Android |
| E1 | Media uploads to R2 with EXIF stripping | apps/media | an uploaded photo has no EXIF |
| E2 | Posts and feed with impact moments and quotas | apps/social | the feed matches the mock-up |
| E3 | Trust and safety: report, moderation, block, rate limits | apps/safety | a reported post is hidden |
| E4 | Notifications: in-app, email, web push, digest | apps/notify | a verification triggers all three |
| E5 | AI assist behind a switch and budget cap (load the `claude-api` skill first) | apps/assist | translation shown; spend logged; the switch disables it |
| E6 | Impact dashboards and "Year in volunteering" | apps/insights | charts render for each role |
| B5 | 3D hero (Blender script and renders) | brand/3d | renders beside the 2D logo |
| T2 | Translation sweep 2 (all ten) and native review | apps/*/locale | zero untranslated; reviewers sign off |
| F1 | PWA: install, offline card, offline check-in queue, push | static/, apps/core | works in airplane mode |
| F2 | Hardening: security review, OWASP ASVS L2, WCAG 2.2 AA, performance, backups, monitoring | docs/SECURITY.md | checklist complete with measured values |
| F3 | Legal pages and public launch (Israel, USA) | apps/pages | reviewed pages live |

### Proposed slices: competitor gaps (2026-10-25; not scheduled)
Features that rival services already offer (competitor research of 2026-10-25, kept outside this repository). The founder places each one in the roadmap above, or drops it. Left out on purpose: background checks (a paid provider charges per check), donations (not in v1) and links to donor databases (after C16).

| # | Goal | Main files | Done when |
|---|---|---|---|
| C13 | Roles and places on a volunteer day: named roles with a number of places each, a waitlist once a role is full, and copying a day to later dates (seen at SignUpGenius, VolunteerHub, Galaxy Digital) | apps/events | a full role offers the waitlist; a freed place goes to the first person waiting; a copied day keeps its roles |
| C14 | Waivers: a nonprofit's waiver text with numbered versions; a day can require it; volunteers accept the current version (typed full name and date) before joining; training and certificate records stay out (seen at Golden, Better Impact, SignUpGenius) | apps/waivers | a day that requires a waiver cannot be joined until the current version is accepted; a new version asks again; the acceptance is in the volunteer's data export |
| C15 | Kiosk mode: a locked full-screen view of a day's rotating code and check-in board for a front-desk tablet; a team member can check in a signed-up volunteer who has no phone, recorded as organiser-verified under that team member's name; never a pick-your-name list (seen at POINT Pro, Galaxy Digital, VolunteerHub) | apps/checkin | leaving kiosk mode asks the team member to sign in again; a team check-in names the team member in the audit trail; the kiosk shows no email address |
| C16 | Hours download: a volunteer downloads their verified hours; a nonprofit team downloads its hours for a date range with display names only, no email addresses; a UTF-8 spreadsheet file so Hebrew and Arabic survive | apps/hours | the file opens in a spreadsheet with Hebrew intact and its totals match the page; a member of another organisation gets 403; a cell starting with =, +, - or @ is escaped (formula injection) |
| C17 | Remote and skills-based days: a day may be remote (no venue pin or geofence; listed under a Remote filter, never on the map) and may name the skills wanted; its hours are verified by the team only (seen at Idealist, Catchafire) | apps/events, apps/hours | a remote day appears under Remote and not on the map; location check-in is not offered; its hours always go to the team's queue |

### Vision slices (2026-10-25)
The founder's vision of 2026-10-25 (`docs/VISION.md`) adds slices G1 to G11 (section 13: claimable nonprofit pages, Active membership and the base 5%, the business pledge, offer inventory, the allocation engine and ledger, donating to the Community Pool, B2B sponsorship, business impact reports, embeddable listings, the reference-ready record) and widens B2, C8, C10 and C12. `docs/SPRINT.md` orders every remaining slice, including C13 to C17 above.

## Owner actions
- Before A2: Google Cloud project with billing (card on file; US$0 within the free tier) and a Neon account.
- Before B3: Resend account and DNS records; reviewed "Stay in touch" privacy notice; crowd-image licence if licensing.
- Before B4: reclaim the 2018 Facebook page and LinkedIn company page; at B4 keep the MX and SPF records.
- Before E1: R2 bucket. Before E5: AI monthly budget. Before T2: native reviewers. Pilot: first partner introductions.

## Legal review (refer to Omer Hanegbi or Omri Siri)
1. Trademark clearance for both names next to "Better Impact" and "BetterGood" (first).
2. Entity status and what the site may claim (C2: an approved page says only "Approved"; it makes no claim about tax-exempt status. Since C3 a matched register number is shown to the reviewer and, on an approved page, as a quiet "Registered nonprofit" line: see item 10). 3. Old tax claims and the taxation of rewards.
4. Volunteer versus employee status (C4: open days carry schema.org JobPosting markup with employmentType VOLUNTEER so search engines can list them: confirm that describing a volunteer day this way is acceptable). 5. Privacy (C2 keeps an invited email address until the invitation is answered, cancelled or the person's account is deleted: confirm): Israel's Amendment 13, US state laws, location data, minors and COPPA, cookies, EU hosting (C4: a day's organizers see the display names of people signed up, never their email addresses: confirm) (C5: the opportunities map loads tiles from OpenFreeMap, a third party, so a visitor's address and the area they look at reach it; "Closest to me" keeps the position in the browser: confirm the privacy notice wording, or whether to proxy or self-host tiles before launch) (C6: an hour entry and its audit trail are kept until the volunteer deletes their account, which deletes them; a deleted verifier is blanked; the team sees volunteers' display names and the volunteer sees the verifier's display name and any decline reason: confirm retention, who may see names and whether a self-reported hour is a record we may hold) (C7: a phone's position is read once at check-in and once at check-out, compared with the venue and dropped; each check-in keeps only inside or outside, the distance from the venue pin in metres and the phone's accuracy, and the team sees flags such as "outside the radius" but never a position; it is kept until the volunteer deletes their account and is part of their data export: confirm that this derived data is acceptable, its retention, whether the check-in notice needs consent wording, and whether hours verified automatically by the geofence are a record we may hold) (C9: a member card shows only the level, no name since 2026-10-25, to anyone holding its 10-minute link, with no sign-in; a card number is stored per person until the account is deleted: confirm whether a business must sign in to check a card, the token lifetime, and what a business may do with the level it sees).
6. Ratings and endorsements, including access rights. 7. Terms, sponsor and voucher terms. 8. Charitable solicitation, if money is ever accepted. 9. Crowd-image licence (the image has been shown publicly since 2026-10-19 by the owner's decision, before the licence is known).
10. Registry data (C3; Omer Hanegbi or Omri Siri decide): (a) GuideStar/Candid is not used: its API licence limits use to evaluating donation recipients and its compilation is proprietary and not for redistribution; decide whether a Candid licence is ever wanted. (b) The ProPublica API is not used in production (non-commercial licence). (c) IRS Publication 78 is used for the US; its pages state no restriction: confirm. (d) data.gov.il "Other (Open)" falls under the general licence (commercial use allowed): confirm, and confirm the attribution we show ("Registrar of Amutot, Ministry of Justice (data.gov.il)") and the clause against use that harms privacy by cross-referencing. (e) What "Registered nonprofit (US EIN ending 1234)" may claim: the number matches the official list and an administrator approved the page; it does not say we checked tax-exempt status or who the registrant is. (f) The number a registrant types and the register's words at that moment are kept with the organization until it is deleted; staff see the whole number, the public page only its last four characters: confirm retention.
11. Rewards page (D2, `data/rewards.json`; Omer Hanegbi or Omri Siri decide): the page shows draft benefit tiers (discount percent, gift card kind and size band, no amounts) with a note that no business has joined yet: may a tier be shown before any business has agreed to honour it, and how may a gift card be described (one business or several together, see items 3 and 7)? Nothing can be redeemed until D2 to D3 are built.
12. Sponsorship plans (D1, `data/plans.json`; Omer Hanegbi or Omri Siri decide): (a) no plan has a price yet; before any amount is shown, confirm the currency, tax and refund wording, the sponsor terms (item 7) and whether offering a number of gift cards, such as 1 to 10,000, may be advertised (items 3 and 8): the owner confirmed on 2026-10-25 that the mock-up's "1-10K" counts cards, not an amount. (b) "Business listed as an official sponsor" and "Logo and links displayed in rotation" promise visibility: confirm they may be offered and how a business may call itself an official sponsor. (c) Choosing a plan records only a business owner's wish, with an audit line (who, from, to, when) kept until the business or the person is deleted; no payment or commitment is taken: confirm the wording "No payment is taken here" and the retention.
13. Waivers and hour downloads (C14, C16; Omer Hanegbi or Omri Siri decide): whether a typed full name and date is a valid acceptance in Israel and the USA, how long an accepted waiver is kept after the volunteer deletes their account, and whether a nonprofit may download volunteers' display names with their hours.
14. Benefit engine and pathways (`docs/VISION.md` section 11; Omer Hanegbi or Omri Siri decide): confirm or correct each of its 13 design guardrails, first the entity type (item 13 there), then whether benefits received for volunteer service are income to the volunteer in the US and Israel and which yearly cap and reporting apply to cash equivalents, whether business-funded benefits put volunteer status at risk, the deterministic allocation (no chance), the member-shared reference record (no consumer report), co-venturer wording for sponsored days, the review rules and the benefits-safe mode notice.
15. Contributions profile (C10, `apps/profiles`, `data/badges.json`; Omer Hanegbi or Omri Siri decide): a profile is private by default and the member may make it public to anyone with the link; it then shows their display name (which may be their real name), level, verified hours, days volunteered and the number of nonprofits and causes, never an email address, nonprofit names, dates or places. Confirm the privacy notice wording and the consent (a plain choice that lists what shows), that `noindex` (a request to search engines, not a block) is enough, whether sharing a verified-hours record needs more than the 18+ self-confirmation, and the badge tiers (DRAFT). The estimated US value of volunteer time (Independent Sector rate) is not shown until the rate and its wording are confirmed; never a value per hour of benefit (`docs/VISION.md` section 11).

## Owner decisions of 2026-10-25 (the owner's own answers; the build sessions do not judge legality, Omer Hanegbi or Omri Siri do)
- Stance: the owner prefers to build what is needed and to avoid a formal briefing, as long as it is legal in the countries it is built for (the United States and Israel). Every item above stays open here until Omer Hanegbi or Omri Siri answer; if a briefing is ever wanted, it goes to Omri Siri first, as a Word document.
- Before public sign-up opens (the pilot is invitation-only until then) these reviews must be finished: privacy notice and location data (item 5), terms of use and sponsor terms (item 7), the age rule, trademark clearance (item 1).
- Age: keep the self-confirmed 18+ box, collect no date of birth; a date of birth only if the reviewers ask for it.
- Map tiles (item 5, C5): keep OpenFreeMap and name it in the privacy notice; proxying or self-hosting only if the reviewers ask.
- Card check at `/v/` (item 5, C9): level only, no name (built in the pull request that records this).
- Rewards page (item 11): keep the draft tiers with the existing note that no business has joined yet.
- Sponsorship plans (item 12): the page stays public with the draft note and a line that no business has joined yet (`launch_notice` in `data/plans.json`, to be switched off when one has and rewards can be redeemed); prices stay empty; the mock-up wording of the promises stays pending review; only a business owner chooses; the gift-card range counts cards; the audit line is kept until the business or the person is deleted.
- Money (item 8): plan fees are agreed and invoiced by people outside the site for now; card payments for plans, and donations, are later slices and need review first.
- Registry (item 10): load both the US and the Israeli lists as planned; the owner runs `scripts/load-registry.sh`; the licence and wording questions in item 10 stay open.
