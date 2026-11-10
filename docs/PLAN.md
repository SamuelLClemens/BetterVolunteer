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
- Goals: verified hours (location, QR, organizer); 20 levels and a member card; rewards funded by businesses; passport profile; ratings and endorsements; people you may have met; community feed; 10 languages; US$0 hosting until there are users.
- Not in v1: private messaging; video uploads (links only); cash payments or donations; app-store apps (v1 is a PWA); background location tracking.

## Architecture decisions (one-line reasons)
- Django 6 + Python 3.13 (uv): conventions give every change a known small home; secure defaults; admin back office; built-in i18n and right-to-left.
- Server-rendered templates + htmx when needed: no Node or build step; real link previews and search indexing.
- One folder per feature, 300-line files, generated `docs/MAP.md`: later edits read few files (token cost).
- gettext catalogues per feature, compiled by polib: no GNU gettext on this Mac; changed English text marks its translations stale automatically.
- The kickoff template's asset-manifest check is dropped: WhiteNoise's hashed static manifest derives cache-busting.
- SQLite locally, PostgreSQL in CI and production: zero local setup; CI catches database differences.
- Location: checked against a geofence at check-in, every 10 minutes while checked in with the day's page open (H4, owner 2026-10-30), and at check-out; raw coordinates discarded; no background tracking and no native app.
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
- US group-ruling subordinates and churches (H6, checked 2026-10-30): the IRS states that subordinate organizations exempt under group rulings are not separately listed in Publication 78 data (https://www.irs.gov/charities-non-profits/exempt-organizations-general-issues-eligible-charitable-donees); the EO BMF lists them with affiliation and foundation codes and is the second US source. Built in H6 (measured 2026-11-03 on `https://www.irs.gov/pub/irs-soi/eo1.csv` to `eo4.csv`, the four regional files, 1,975,975 records; codes from the IRS file description `https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf`, January 2026): kept are current (status 01), deductible (1), publicly supported (foundation 10 to 18 and 21 to 25) 501(c)(3) records that are churches (foundation 10) or subordinates in a group ruling (affiliation 9) and that Publication 78 does not list as a public charity: 117,040 churches and 105,557 subordinates, 222,597 entries, read in 29 s (389,235 qualify in all; 166,638 churches are already in Publication 78, no subordinate is). The street and the in-care-of person are not read. 24,095 other 501(c)(3) records that Publication 78 lacks (neither church nor subordinate) are not loaded.
- Israeli public-benefit companies and endowments (H6, checked 2026-10-30): resource `85e40960-5426-4f4c-874f-2d1ec1b94609` of `moj-amutot` (1,500 rows, last modified 2023-12-07, "Other (Open)") and the dataset `hekdeshot`, Registrar of Endowments (3,209 rows, "Creative Commons Attribution"). Not used: `molsa-volunteering-coordinators` (named people with phone numbers and email addresses). Found in H6 (2026-11-03): the amutot resource already holds the public-benefit companies (1,948 numbers, prefixes 51, 52 and 56, with the "(חל"צ)" ending) with newer statuses; the companies resource is older (2023-12-07), shares 1,448 numbers with it (84 differ on active or not, the newer one wins) and adds 52 only it has (39 active); the load marks a company by its number in the companies resource or its name, 2,000 in all. Endowments: resource `f70898aa-9d47-47b2-b1bc-ec736b76bfe2` of `hekdeshot` ("general information", 3,201 rows; number, name and status are read; 3,197 entries).
- Opportunity feeds and identity providers (2026-10-30): no open opportunity feed exists for either country; Idealist and Points of Light offer partner APIs with unknown terms and price; identity provider Didit, switched off. Tables with links and dates: `docs/RESEARCH.md`.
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
| C9 | 20 fruit levels (Apple at 8 verified hours to Watermelon at 2080; 30 until the owner cut it to 20 on 2026-11-02), member card, business verify page | apps/levels, data/levels.json | the level rises; an expired card is rejected |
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
| D2 | Rewards page: donating your benefits back into the system is its first option (founder, 2026-10-24; built 2026-11-02 as a switch and a Claim or Donate choice on each level's benefit, saved only); discounts by level, redemption by card scan, business stats | apps/rewards | the redemption is counted |
| D3 | Vouchers for levels 6–20: claim, show, redeem once, expiry | apps/rewards | a second redemption is rejected |
| D4 | Donate rewards; co-sponsored gifts | apps/rewards | a voucher is donated to a nonprofit |
| D5 | Business teams; sponsor an event | apps/teams | staff hours roll up |
| D6 | Perks near me; Google Wallet member pass | apps/rewards | the pass saves on Android |
| E1 | Media uploads with EXIF stripping (scope widened 2026-10-30: Owner's requests of 2026-10-30) | apps/media | an uploaded photo has no EXIF |
| E2 | Posts and feed with impact moments and quotas | apps/social | the feed matches the mock-up |
| E3 | Trust and safety: report, moderation, block, rate limits (report and hide for profiles and images pulled forward as E3a, 2026-10-30) | apps/safety | a reported post is hidden |
| E4 | Notifications: in-app, email, web push, digest (notices of 2026-10-30 added: E4 (widened) below) | apps/notify | a verification triggers all three |
| E5 | AI assist behind a switch and budget cap (load the `claude-api` skill first) | apps/assist | translation shown; spend logged; the switch disables it |
| E6 | Impact dashboards and "Year in volunteering" | apps/insights | charts render for each role |
| B5 | 3D hero (Blender script and renders) | brand/3d | renders beside the 2D logo |
| T2 | Translation sweep 2 (all ten) and native review | apps/*/locale | zero untranslated; reviewers sign off |
| F1 | PWA: install, offline card, offline check-in queue, push | static/, apps/core | works in airplane mode; hours, levels and Active are never served from the cache, and the offline card shows its level "as of <date and time>" (2026-10-30) |
| F2 | Hardening: security review, OWASP ASVS L2, WCAG 2.2 AA, performance, backups, monitoring | docs/SECURITY.md | checklist complete with measured values |
| F3 | Legal pages and public launch (Israel, USA) | apps/pages | reviewed pages live |

### Proposed slices: competitor gaps (2026-10-25; not scheduled)
Features that rival services already offer (competitor research of 2026-10-25, kept outside this repository). The founder places each one in the roadmap above, or drops it. Left out on purpose: background checks (a paid provider charges per check), donations (not in v1) and links to donor databases (after C16).

| # | Goal | Main files | Done when |
|---|---|---|---|
| C13 | Roles and places on a volunteer day: named roles with a number of places each, a waitlist once a role is full, and copying a day to later dates (seen at SignUpGenius, VolunteerHub, Galaxy Digital) | apps/events | a full role offers the waitlist; a freed place goes to the first person waiting; a copied day keeps its roles |
| C14 | Waivers: a nonprofit's waiver text with numbered versions; a day can require it; volunteers accept the current version (typed full name and date) before joining; training and certificate records stay out (seen at Golden, Better Impact, SignUpGenius) | apps/waivers | a day that requires a waiver cannot be joined until the current version is accepted; a new version asks again; the acceptance is in the volunteer's data export |
| C15 | (Pulled forward and widened as P2, 2026-10-30.) Kiosk mode: a locked full-screen view of a day's rotating code and check-in board for a front-desk tablet; a team member can check in a signed-up volunteer who has no phone, recorded as organiser-verified under that team member's name; never a pick-your-name list (seen at POINT Pro, Galaxy Digital, VolunteerHub) | apps/checkin | leaving kiosk mode asks the team member to sign in again; a team check-in names the team member in the audit trail; the kiosk shows no email address |
| C16 | Hours download: a volunteer downloads their verified hours; a nonprofit team downloads its hours for a date range with display names only, no email addresses; a UTF-8 spreadsheet file so Hebrew and Arabic survive | apps/hours | the file opens in a spreadsheet with Hebrew intact and its totals match the page; a member of another organisation gets 403; a cell starting with =, +, - or @ is escaped (formula injection) |
| C17 | Remote and skills-based days: a day may be remote (no venue pin or geofence; listed under a Remote filter, never on the map) and may name the skills wanted; its hours are verified by the team only (seen at Idealist, Catchafire) | apps/events, apps/hours | a remote day appears under Remote and not on the map; location check-in is not offered; its hours always go to the team's queue |

### Vision slices (2026-10-25)
The founder's vision of 2026-10-25 (`docs/VISION.md`) adds slices G1 to G11 (section 13: claimable nonprofit pages, Active membership and the base 5%, the business pledge, offer inventory, the allocation engine and ledger, donating to the Community Pool, B2B sponsorship, business impact reports, embeddable listings, the reference-ready record) and widens B2, C8, C10 and C12. `docs/SPRINT.md` orders every remaining slice, including C13 to C17 above.

## Owner actions
- Before A2: Google Cloud project with billing (card on file; US$0 within the free tier) and a Neon account.
- Before B3: Resend account and DNS records; reviewed "Stay in touch" privacy notice; crowd-image licence if licensing.
- Before B4: reclaim the 2018 Facebook page and LinkedIn company page; at B4 keep the MX and SPF records.
- Before E1: a private images bucket in europe-west1, made by the go-live session like the claim-documents bucket (R2 dropped 2026-10-30: one provider and no stored keys). Before E5: AI monthly budget. Before T2: native reviewers. Pilot: first partner introductions.
- From the plan of 2026-10-30: the mascot facts (legal item 20); the inquiries to Idealist and Points of Light (`docs/RESEARCH.md` section 2); a budget before identity checks are switched on (ID1); the design direction at the end of B6; the scheduled jobs of H5 and S2 and the images bucket of E1 (go-live session).

## Legal review (refer to Omer Hanegbi or Omri Siri)
1. Trademark clearance for both names next to "Better Impact" and "BetterGood" (first).
2. Entity status and what the site may claim (C2: an approved page says only "Approved"; it makes no claim about tax-exempt status. Since C3 a matched register number is shown to the reviewer and, on an approved page, as a quiet "Registered nonprofit" line: see item 10). 3. Old tax claims and the taxation of rewards.
4. Volunteer versus employee status (C4: open days carry schema.org JobPosting markup with employmentType VOLUNTEER so search engines can list them: confirm that describing a volunteer day this way is acceptable). 5. Privacy (C2 keeps an invited email address until the invitation is answered, cancelled or the person's account is deleted: confirm): Israel's Amendment 13, US state laws, location data, minors and COPPA, cookies, EU hosting (C4: a day's organizers see the display names of people signed up, never their email addresses: confirm) (C5: the opportunities map loads tiles from OpenFreeMap, a third party, so a visitor's address and the area they look at reach it; "Closest to me" keeps the position in the browser: confirm the privacy notice wording, or whether to proxy or self-host tiles before launch) (C6: an hour entry and its audit trail are kept until the volunteer deletes their account, which deletes them; a deleted verifier is blanked; the team sees volunteers' display names and the volunteer sees the verifier's display name and any decline reason: confirm retention, who may see names and whether a self-reported hour is a record we may hold) (C7: a phone's position is read once at check-in and once at check-out, compared with the venue and dropped; each check-in keeps only inside or outside, the distance from the venue pin in metres and the phone's accuracy, and the team sees flags such as "outside the radius" but never a position; it is kept until the volunteer deletes their account and is part of their data export: confirm that this derived data is acceptable, its retention, whether the check-in notice needs consent wording, and whether hours verified automatically by the geofence are a record we may hold) (C9: a member card shows only the level, no name since 2026-10-25, to anyone holding its 10-minute link, with no sign-in; a card number is stored per person until the account is deleted: confirm whether a business must sign in to check a card, the token lifetime, and what a business may do with the level it sees).
6. Ratings and endorsements, including access rights. 7. Terms, sponsor and voucher terms. 8. Charitable solicitation, if money is ever accepted. 9. Crowd-image licence (the image has been shown publicly since 2026-10-19 by the owner's decision, before the licence is known).
10. Registry data (C3; Omer Hanegbi or Omri Siri decide): (a) GuideStar/Candid is not used: its API licence limits use to evaluating donation recipients and its compilation is proprietary and not for redistribution; decide whether a Candid licence is ever wanted. (b) The ProPublica API is not used in production (non-commercial licence). (c) IRS Publication 78 is used for the US; its pages state no restriction: confirm. (d) data.gov.il "Other (Open)" falls under the general licence (commercial use allowed): confirm, and confirm the attribution we show ("Registrar of Amutot, Ministry of Justice (data.gov.il)") and the clause against use that harms privacy by cross-referencing. (e) What "Registered nonprofit (US EIN ending 1234)" may claim: the number matches the official list and an administrator approved the page; it does not say we checked tax-exempt status or who the registrant is. (f) The number a registrant types and the register's words at that moment are kept with the organization until it is deleted; staff see the whole number, the public page only its last four characters: confirm retention.
11. Rewards page (D2, `data/rewards.json`; Omer Hanegbi or Omri Siri decide): the page shows draft benefit tiers (since G2 the flat base discount percent plus pool access numbers, gift card kind and size band, no amounts) with a note that no business has joined yet: may a tier be shown before any business has agreed to honour it, and how may a gift card be described (one business or several together, see items 3 and 7)? Nothing can be redeemed until D2 to D3 are built.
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
16. Reviews, coordinator ratings and endorsements (C8, `apps/ratings`, `data/ratings.json`; Omer Hanegbi or Omri Siri decide): (a) a public review shows the writer's first name and a "Verified volunteer" mark, stays until the writer withdraws it or deletes the account, and staff may hide it; the nonprofit's one public reply is kept with it: confirm that a first name is acceptable and the retention. (b) Coordinator ratings (approve or not, with a note of up to 300 characters) are private to the rated coordinator and the nonprofit's owners and admins, are shown without the volunteer's name, and become public only as one approval share from 5 ratings (founder, 2026-10-27): confirm that with few ratings a volunteer may be guessed from a note, and the rated person's access rights (item 6). (c) An endorsement (skills and an optional recommendation of up to 600 characters) is written by an owner, admin or coordinator for a volunteer with verified hours at their nonprofit and is shown only after the volunteer accepts it; on a public profile it names the endorser's first name and role, never the nonprofit: confirm that wording and whether the nonprofit may be named. (d) Reports of a review are kept with the review until it is deleted. Peer endorsements between volunteers are not built until it is decided whether volunteers may see who else was at a day (item 5). (e) VISION section 7 lists a "Reviewer" badge and a "reviews written" tile, but section 11 says reviews are never rewarded: neither is built, and the founder decides.
17. Active membership (G2, `apps/levels`, `data/rewards.json`; Omer Hanegbi or Omri Siri decide): (a) the card page and the 10-minute business check at `/v/<token>` now tell anyone holding the link whether the member is Active (8 verified hours in the last 365 days) or Not active, next to the level and still with no name or hours; a Not active card also tells the business that the base member discount does not apply: confirm that this status may be shown without a sign-in, who may see it, and the token lifetime (see item 5, C9). (b) The status and the level are computed on each read, never stored. (c) The rolling window and the 8 hours are the founder's rule of 2026-10-25, a policy default. (d) `data/rewards.json` no longer promises a percent per level: a flat 5% base for Active members plus level-weighted pool access (early access, offer size, claims a month), all DRAFT; confirm that a base discount may be shown as the same "5% off at participating businesses" before any business has pledged it (item 11), and whether a Not active member may still claim from the pool (not decided; G2 builds no pool).
18. Claim documents (G1c, `apps/orgs/documents.py`; Omer Hanegbi or Omri Siri decide): (a) a church or public agency that is in no register may give the reviewer up to 3 documents (PDF, JPG or PNG, 5 MB each) to show it acts for the organization; the form tells people not to send identity cards, passports, bank details or anyone's home address, but a letter can still carry a person's name and address, so confirm whether holding it at all is acceptable and under which privacy notice; (b) most conservative retention built: each file is deleted the moment the claim is decided (approved, rejected or closed), or when the person takes it back or deletes their account, and only the record stays (kind, file name the person gave, size, who uploaded, when, when deleted); say whether that record, or a short keeping period for the file, is wanted for disputes; (c) the files sit in a private bucket that only the review team's staff accounts can open, as downloads, and each opening is logged with the document and staff account numbers; confirm the bucket region (Europe, europe-west1) is acceptable for documents from Israel and the USA; (d) no virus scan yet.

## Owner's requests of 2026-10-30 (expert-council plan)
Planned in one session from the expert-council prompt of 2026-10-30 (folded into this section, `docs/VISION.md`
sections 3, 9, 13 and 15, `docs/SPRINT.md` and `docs/RESEARCH.md`, then deleted). Seats: principal engineer;
product lead for social and membership products; visual and brand designer; accessibility and older-adult
specialist; volunteer-management expert; trust, safety and identity lead; security engineer; psychologist; data and
AI-accuracy specialist; logistics lead; growth lead. The lawyers' seat belongs to Omer Hanegbi and Omri Siri (items 19
to 27 below). Nothing here is built yet.

### The owner's words (verbatim, 2026-10-30)
> all the nonprofits should be in the system so that when a user goes to log hours they can log their hours in that recognized nonprofit
>
> maybe there is a nicer way to discplay the time in hours and mins but limit it to 15 min intervals
>
> Hours should get logged by the user and verified by the nonprofit but also can be verified using location info that puts the user at the nonprofit during that time window. there needs to be a way to edit hours and the system should use location enough to where it should always be shared by the user and the app always needs to know where the user is
>
> This entire program needs to work on a high tech platform and network, such that we are building now, but also with printable qr codes and cards for users who are elderly and not tech savy. There needs to be both.
>
> Users need to be able to edit their profiles and add a background top banner photo and also a personal photo if they want. They should also be able to make a cartoon image of themselves or avatar as it were of themselves if they don't want to use a photo. I think we need to require some sort of documentation to prove users are who they say they are so that we don't get into any issues like a license or passport but then we need to have very tight security around that and no infromation can ever be compromised due to our error or on our side ever!
>
> I just think that way we can prove age and also if there are any issues with the volunteers there is a way to connect with them so that no one abuses the system, or the volunteering, but there needs to be a good way to do all this that is respectful safe and safe and safe and gentle and makes sense
>
> also the design of the app needs to be updated and feel far more modern and fun and professional and light and like facebook meets linkedin and groupon meets diners club a place where people feel safe and can connect with other volunteers, find volunteering ops and do it all in a safe and fun way
>
> all the nonprofits and all the nonprofit opportunities and jobs and everything volunteering related should be in this app. What can we get into the app to share with users from the start that are reliable and can be updated regularly
>
> The app changes we make need to be reflected for new and current and old users and all updates should be seamlessly folded into the app without the information or hours logged or anything ever lost! rule for the site never to lose someones hours or benefits and the users have a year and a half to keep their logged hours so every year users start to get sent a notice that in 6 months they will start again pre-apple. they need to give 8 hours to keep their membership status at apple and if they a higher level then they can keep it for 5 years as long as they keep giving 8 to stay current yearly and they start to loss the rest after 3 years and then at 5 it goes to 0 again if they haven't given any time.
>
> also the logo is a fun character and mascot and I want to make sure it is legal to use it and what would it take to trademark it and is that possible
>
> also you are the expert in everything regarding app development and you are in a room full of the formost experts on designing apps, user functionality and experience expert, lawyers, art designers, experienced expert social platform designers and volunteer experts, psychologists, ai accuracy expert, logistics expert, and anyone else that is relevant here, and you are working out how to do all this and improve the site dramatically to be far better designed and executed and also to be a polished and beautiful site that is used by millions

### The owner's answers (verbatim, 2026-10-30)
- Location: "During volunteering (Recommended)". Identity: "Provider checks it (Recommended)". Hours rule: "hours stay
  but moved to an outdated hour bucket".
- Level hold: "While Active (Recommended)". Returning: "Stay outdated (Recommended)". Old notes: "No time limit
  (Recommended)". When to verify: "When it matters (Recommended)".
- Paper path: "Assisted, no helper yet (Recommended)". Identity provider: "first one but we keep it in the background
  and dont use it until we have a budget for now everything needs to stay free for us". Mascot: "I found an image
  online and augmented it with a different (world head)". Queue: "G3 and C12 first".

### Decisions (owner, 2026-10-30)
1. Location is read during volunteering only: at check-in, every 10 minutes while checked in with the day's page open,
   and at check-out. Each reading is compared with the venue and dropped. No background tracking and no native app.
2. Identity and age: a specialist provider checks a licence or passport and a selfie; the site keeps only the outcome
   (verified, over 18, date, provider, provider reference), never images or document numbers. People without
   smartphones are checked in person by a team member, nothing copied. Provider: Didit, built behind a switch and kept
   off until the owner approves a budget. Omer Hanegbi or Omri Siri approve before it is built (item 19).
3. Identity is asked only when it matters: before a benefit with a cash value, a public profile with a photo, a team
   role at a nonprofit, or after a report. Joining, logging hours, check-in, Active, the base 5% card and a private
   profile ask nothing. While the provider is off these moments ask nothing new (the 18+ box stays) and the in-person
   check is the only route.
4. Everything stays free for now: no paid service (identity checks, printing, data feeds) until the owner approves a
   budget with a quoted cost.
5. Hours are never deleted. Each verified hour is current or outdated, computed on every read: while the member is
   Active (8 verified hours in 365 days) every hour stays current, with no time limit; after Active ends, Apple holds 6
   more months (18 months after the hours), a higher level holds 2 more years (3 years after the last hours) and then
   fades evenly, oldest hours first, to no fruit 2 years later (5 years after the last hours); 8 hours make the member
   Active again and stop the fade; outdated hours stay outdated, in history and export. The level counts current hours;
   benefits already granted are never taken back (`docs/VISION.md` section 3).
6. Notes at an unclaimed register entry: the 60-day limit applies when the note is written; once the nonprofit joins,
   the note can be sent at any time.
7. Paper path: a team member registers a person who has no email or smartphone at the venue, with recorded consent;
   the person gets a printed card; nobody acts for a member (no helper role) until Omer Hanegbi or Omri Siri review it.
8. Queue: G3 and C12 first, then the slices below in the order of `docs/SPRINT.md`.

### Recommendations by work item
1. Hours at every recognized nonprofit (H1 to H6). One Log hours page searches joined nonprofits and both registers
   (Hebrew or English name, or number); a note at a register entry reaches the team's queue when the nonprofit's claim
   is approved, if the member left "Send to the team when it joins" ticked, and the queue marks it "Noted on <date>";
   Start and End in 15-minute steps sit beside the exact minutes that check-ins keep; every edit keeps its history;
   location only confirms what the member logged; registers refresh monthly by a scheduled job and gain the IRS EO BMF,
   Israeli public-benefit companies and endowments. Seats: engineer (additive fields, a send that cannot double),
   volunteer-management expert (late notes are marked, not hidden), psychologist (no quietly stranded notes), security
   engineer (no coordinates kept), data specialist (both name columns searched; Hebrew final letters and the
   register's `~` repaired; each month report the share of rule-verified entries later reported or reversed as the
   measured error rate of the location rule). Questions: none for the owner; items 21, 26 and 27.
2. Paper and digital, both first-class (P1 to P3). A printed card whose QR identifies the member only to a signed-in
   team member; team check-in by scanning it (C15 pulled forward as P2), recorded as organizer-verified under the team
   member's name; a printable daily sign-in sheet and a fast team page to type it in; assisted sign-up (decision 7).
   Logistics: the member prints at home or at a library, or the nonprofit prints for its volunteers on plain paper or
   card stock at its own small cost; Better Volunteer prints and pays nothing (decision 4); plastic cards from a print
   service only with a budget. A lost card is reissued by the member or a team member and the old QR stops working at
   once. A venue poster carries the day page's QR, which only opens the page; never the check-in code, because a photo
   of a fixed code would let someone check in from home (C7's code rotates for that reason). Seats: accessibility
   specialist (large type, 200% zoom, Hebrew and Arabic), logistics lead, trust and safety lead (a card never signs
   anyone in), volunteer-management expert (one keyboard-only screen per sheet). Questions: items 22 and 23.
3. Profiles people enjoy (E1, E3a, E1b, AV1). Media plumbing first, then report and hide, then banner and photo with
   crop, shown only on public profiles, and an avatar builder from CC0 parts (`docs/RESEARCH.md` section 3). No face
   photo is ever sent to an AI service. Seats: designer, security engineer, trust and safety lead, product lead.
   Owner action: the go-live session makes the private images bucket. Question: item 24.
4. Identity and age through a provider (ID1). Didit (`docs/RESEARCH.md` section 1: the lowest price, EU processing,
   deletion by API, Israeli documents listed), switched off until a budget. Safety purpose: verified identity, reports
   (E3) and a staff-only way to reach a member (the account email, used by staff only after a report, never shown to
   nonprofits or businesses). Never a criminal-history check, label or filter; minors stay out until the legal review
   says otherwise. Seats: trust and safety lead, security engineer, engineer, accessibility specialist (the in-person
   route). Question: item 19.
5. Status that rewards staying active and loses nothing (S1, S2, with E4). Decision 5, computed from `worked_on` and
   `data/status.json` (DRAFT) with an `effective_from` date no earlier than six months after S2 sends its first notice,
   so nobody loses a fruit without warning. Reminders are encouraging, specific and carry one action ("8 hours before 1
   March keeps your Mango"), never shaming, with an opt-out; a returning member reads "Welcome back. Your <N> hours stay
   in your history." The three timelines are in `docs/VISION.md` section 3 and become S1's tests. Seats: psychologist,
   product lead (status that is earned and kept, as with card and airline tiers), engineer (a pure function, nothing
   stored). Question: item 25.
6. A modern, light, fun, professional design (B6, B7). The brief and three directions are in `docs/VISION.md` section
   9; B6 shows them on staff-only pages, the owner picks one, and B7 rolls it out tokens first. The dark crowd hero and
   the other brand non-negotiables stay unless the owner says otherwise; the mascot's use is not widened until item 20
   is answered. Seats: designer, accessibility specialist, product lead. Question: the owner picks a direction at the
   end of B6.
7. Everything volunteering, from reliable sources (H6, R1). `docs/RESEARCH.md` section 2: first the IRS EO BMF, then
   the Israeli public-benefit companies and endowments (both free and official), then a terms-and-price inquiry to
   Idealist (which merged with VolunteerMatch in January 2025) and Points of Light. No scraping against a site's terms;
   no paid source without the owner; paid jobs wait for item 4. Seats: data specialist, growth lead. Owner action: send
   the two inquiries, or ask a session to draft them. Question: item 26.
8. The mascot and the names. Item 20 holds the facts and the questions; the trademark searches are in
   `docs/RESEARCH.md` section 4, without conclusions. B1 (the vector redraw) waits for that answer, because a redraw of
   a figure whose source image is not cleared carries the same question into the new files. Item 1 stays first.
   Owner action: find and keep the original image's address, the date it was found and the earliest files.
9. Never lose anything through any update. Every row below carries a data-safety note; no slice deletes or rewrites
   hours, notes, history or benefits; "outdated" is computed. Updates reach every member on deploy (server-rendered
   pages, hashed static files). F1's service worker caches static files and the card's number and QR only; hours,
   levels and Active are network-only, and the offline card shows its level "as of <date and time>".
10. Built for millions: the capacity plan below. US$0 until a measured trigger.

### Slice rows (2026-10-30)
| # | Goal | Main files | Done when | Data safety |
|---|---|---|---|---|
| H1 | One Log hours page: one search finds joined nonprofits and both registers; a register entry keeps the hours as a note (G1b) with "Send to the team when it joins" ticked by default; approving the claim sends each ticked note once through `services.log`, the 60-day limit counted from the day it was noted (decision 6); limits that still apply leave the note waiting with a message; the queue shows "Noted on <date>" | apps/hours (views.py, forms.py, selfreport.py, unclaimed.py), apps/orgs (claim approval), apps/orgs/registry | one search finds a joined nonprofit and an unclaimed entry in en and he; approving a claim twice sends each note once; a note written on day 10 and sent on day 400 reaches the queue | additive migration: `SelfReportedHours.send_on_join` (default true) and `HourEntry.noted_on` (null); no row rewritten; the send is keyed by the note, so a retry cannot double it |
| H2 | Start and End: the log form asks Start and End in 15-minute steps (End may pass midnight; 15 min to 12 h) and stores the minutes they imply; older entries show only their length; check-in entries keep their exact minutes and show their clock times; `format_duration` ("2 h 15 min") stays the one formatter (strings to T1) | apps/hours (forms.py, models.py, services.py, templates) | 09:00 to 11:15 stores 135 minutes and reads "2 h 15 min" in en and he; an older entry looks unchanged; a 137-minute check-in entry still reads "2 h 17 min" | additive nullable `HourEntry.starts_at`, `ends_at` and `tz`; `minutes` stays the truth and is never recomputed for existing rows; no backfill |
| H3 | Edit with history: a pending entry is edited in place by its volunteer, each change an audit line with the old and new values; a verified entry is corrected by "Ask to correct", a new pending entry linked to it while the verified one keeps counting; approval marks the old one "Corrected" (it stops counting and stays in history), a decline leaves it standing; declined and withdrawn entries are final; the volunteer sees the whole trail on the entry's page | apps/hours (models.py, services.py, verify.py, views.py) | a pending edit shows its audit line; correcting a verified 3 h entry to 4 h keeps the total at 3 h until approval, then 4 h; a decline keeps 3 h; tests for anonymous, other-organization and owner access | additive migration: `HourEntry.corrects` (null), status "corrected" and audit action "edited" (choice additions); a verified row is never edited; audit lines stay add-only |
| H4 | Location evidence: (a) a hand-logged entry whose day, nonprofit and Start to End sit inside the member's clean check-in at that venue verifies by a named rule, and hours a check-in already made are never logged twice; (b) while checked in with the day's page open and visible, the page reads the position every 10 minutes, nothing in the background, nothing kept in the browser, each reading compared and dropped; (c) a missed check-out offers the last inside reading as the end: within 10 minutes of it the entry verifies by rule, otherwise the team decides; (d) a consent screen before the first location use and a privacy-page section | apps/checkin (services.py, views.py, static/checkin/), apps/hours/automatic.py, apps/pages | no coordinate is stored anywhere (database test); a recovered check-out verifies naming its rule; without consent, check-in still works and the hours go to the team; the script stays inside the 30 KB budget | additive fields on `CheckIn` (`readings_inside`, `readings_outside`, `readings_none` default 0, `last_inside_at` null); new `AUTO_RULES` values; an add-only `LocationConsent` table (who, when, text version) |
| H5 | Register refresh (specified here; the go-live session builds the workflow): a monthly run of `scripts/load-registry.sh` for US and IL loads a new table, refuses to swap when the download is short or the row count falls by more than 5%, swaps in one transaction and logs added, changed and removed counts; an entry that leaves the register keeps its notes and reads "No longer in the register" | .github/workflows/ (go-live), scripts/load-registry.sh, apps/orgs/registry | a dry run prints the three counts; a cut-short download leaves the live table untouched; a note at a removed entry still shows in the member's hours | register rows are public, reloadable and excluded from backups (PR 50); notes hold country and number, not a row, so a reload cannot orphan them |
| H6 | Register coverage: the IRS EO BMF as a second US source (group-ruling subordinates and church codes), the Israeli public-benefit companies and the Registrar of Endowments behind the same adapter, each with its source and licence line (`docs/RESEARCH.md` section 2) | apps/orgs/registry, scripts/load-registry.sh, apps/orgs/README.md | a subordinate missing from Publication 78 has an unclaimed page; an Israeli public-benefit company and an endowment are found by name; the database size is measured before and after | public rows only, reloadable, excluded from backups; stop and report if the database would pass 700 MB (Neon Free blocks writes at 1 GB) |
| E4 (widened) | Notices for this plan as part of E4: hours decided, correction decided, notes sent on a claim, status notices (S2); in-app always, email per kind with an opt-out; each day's email count logged against the Resend Free limit (100 a day, shared with Mekong) | apps/notify | each kind can be switched off by the member; the day's email count is visible to staff | add-only notice log |
| P1 | Printable member card at `/card/print/`: credit-card size and an A4 or Letter sheet with cut marks, large type, Hebrew and Arabic; the QR holds a long-lived signed card token (number and version) that shows the display name, level and Active only to a signed-in team member of an approved organization where the member joined a day or has hours; anyone else sees valid or replaced and the level, as at `/v/`; it never signs anyone in and never shows hours; reissuing raises the version and the old card reads "This card was replaced" | apps/levels (views.py, services.py, templates), apps/core (print styles) | a coordinator's scan shows the name; anyone else sees no name; an old card reads "replaced" after a reissue; the print page holds at 200% zoom in en, he and ar | additive `Card.version` (default 1) and an add-only reissue log; card numbers never change |
| P2 | Team check-in by card and assisted sign-up (C15 pulled forward and widened): a kiosk view of the day for a front-desk device; a team member scans a printed card (the camera through `BarcodeDetector` where the browser has it, otherwise the number typed) to check a member in and out, recorded as organizer-verified under the team member's name; a team member registers a person with no email or smartphone after reading the consent text aloud and hearing them confirm they are 18 or older, under an internal address in the reserved `.invalid` domain that never receives mail; that member cannot sign in, and staff handle their export and deletion on request; no helper role (decision 7) | apps/checkin, apps/accounts (assisted.py), apps/levels | a scanned card checks in a signed-up member and the trail names the team member; an assisted member's hours count; leaving kiosk mode asks for the team member's sign-in again; the kiosk shows no email address; the mailer never sends to `.invalid` | additive `AssistedMember` table (user, registered by, consent text version, date); the user table is unchanged (the `.invalid` address fills the email field); hours and check-ins use the existing tables |
| P3 | Paper sign-in sheet: a printable sheet per day (signed-up members, blank rows, Start and End columns, the QR of the day's page) and a team page that types a sheet in, one line per person, matched by card number or among the day's sign-ups; each line is an organizer-verified entry with the audit note "Entered from the paper sheet by <team member>"; a second line for the same person and day is refused | apps/events (sheet print), apps/hours (sheet entry) | ten lines go in on one screen with the keyboard only; each has its trail; a duplicate is refused | additive `HourEntry` source "sheet" (a choice addition); add-only audit lines |
| B6 | Three design directions (`docs/VISION.md` section 9) on staff-only pages under `/styleguide/directions/`: profile with banner and photo, member home with feed, opportunities, offers and the member card, each at 375 and 1280 px in light and dark; the owner picks one | apps/core (styleguide templates), static/css (direction files loaded only there) | `scripts/shot.py` captures 3 directions x 5 screens x 2 widths x 2 themes; the owner's choice is recorded here | no data change; nothing public changes |
| B7 | Design system v3 from the chosen direction: tokens and shared parts first, then pages one at a time; brand non-negotiables change only with the owner's word | static/css, apps/core, then each feature's templates | the styleguide shows every part in light, dark, LTR and RTL; contrast tests pass; LCP under 2.0 s, CLS under 0.05, JavaScript under 30 KB, measured | no data change |
| E1 (widened) | Media first: a private Cloud Storage bucket in europe-west1 that only Cloud Run's service account reads and writes (no keys), like the claim documents; JPEG, PNG or WebP only, type read from the bytes; at most 10 MB in; re-encoded by Pillow (a new dependency) to at most 2048 px, which drops EXIF and anything hidden in the file; served through our own view, so `img-src` stays `'self'`, and only the crop page adds `blob:` for its preview; off (404) where the bucket is not configured | apps/media, config/settings/base.py (CSP), pyproject.toml | a JPEG with GPS EXIF comes back with none (test); a PDF named .jpg is refused; an 11 MB file is refused; no image address points at the bucket | additive `media.Image` table (owner, kind, key, size, created, removed); removing an image deletes the file and keeps the row; the bucket's 7-day soft delete is the only copy after that (item 24) |
| E3a | Report and hide for profiles and images (the part of E3 that must come before any public photo): signed-in people report a profile or an image; staff hide it in the admin; its owner sees it hidden with the reason; rate-limited | apps/safety | a hidden photo leaves the public page on the next request; its owner sees why | additive report table and hide flag; a report stays with its item |
| E1b | Banner (3:1) and profile photo (1:1) with crop on `/profile/`, shown only where the profile is public and only once E3a exists; the link preview uses the photo only on a public profile; removing a photo brings back the avatar or initials | apps/profiles, apps/media | a private profile's photo is a 404 to everyone but its owner (test); a public profile shows it | additive nullable `Profile.photo` and `Profile.banner` |
| AV1 | Avatar builder from CC0 SVG parts (`docs/RESEARCH.md` section 3): skin tone, hair, face, accessories, background; choices stored as part names and drawn server-side from our own files only; licence, designer, source and date beside the parts; no face photo goes to any AI service | apps/profiles (avatar.py), data/avatar/ (parts and LICENSE) | an avatar of five choices shows on the profile and on home in light and dark; the licence file lists every style | additive `Profile.avatar` (JSON, default empty) |
| ID1 | Identity and age through Didit, built and switched off (decisions 2 to 4): start a hosted check (POST, then redirect), accept only a signed webhook, keep the outcome (verified, over 18, date, provider, reference, method), delete the provider's session by API right after; an in-person check by a team member who sees a document and copies nothing; `data/identity.json` (DRAFT) lists the moments, each off while `BV_IDENTITY_PROVIDER` is unset; minors stay out | apps/identity, data/identity.json, config/settings/base.py (`form-action` for the start route only) | with the switch unset, no request leaves for the provider and nothing changes for members (test); a webhook with a bad signature is refused; the outcome model has no name, number or image field (test); an in-person check names the team member | additive `IdentityCheck` table; users unchanged; the secret lives in Secret Manager (go-live track); deleting the account deletes its outcomes unless item 19 says otherwise |
| S1 | Current and outdated hours (decision 5): computed on every read from verified hours' `worked_on` and `data/status.json` (DRAFT: 8 h in 365 days, Apple grace 6 months, hold 2 years, fade 2 years, `effective_from`); the level counts current hours; Active is unchanged; hours, profile, card and export show both buckets; benefits already granted are never taken back | apps/levels (status.py, services.py), apps/hours (export), apps/profiles, data/status.json | timelines T1 to T3 and the Apple case (`docs/VISION.md` section 3) pass as tests with fixed dates; a member's total verified hours never falls; the export lists each hour with its bucket | no migration and nothing stored; DRAFT data file; nothing outdates before `effective_from` |
| S2 | Status reminders: a daily job (the go-live session schedules it) sends E4 notices 30 days before Active ends, on the day it ends with the date the fruit is safe until, 6 months and 1 month before the fade starts, and before each step down; at most one a month per member; opt-out per kind (in-app stays) | apps/notify, apps/levels | running the job twice sends nothing twice; an opted-out member gets in-app notices only; the wording is reviewed in en and he | add-only notice log; the job only reads hours |
| R1 | Opportunity feed (waits for the inquiry in `docs/RESEARCH.md` section 2, the owner's approval of any cost and item 26): one partner's opportunities imported read-only, labelled with source and link, refreshed daily, removed when the source removes them; never scraped | apps/events (importer) | an imported day links to its source and leaves when the source drops it | imported rows in their own table, reloadable; joins never point at imported rows |

### Capacity plan (plan only, 2026-10-30; prices in `docs/RESEARCH.md` section 5)
| Resource | Today | Free limit | Trigger (measured) | Next step | Cost of the step |
|---|---|---|---|---|---|
| Database (Neon Free, Frankfurt) | register tables about 176 MB (US 164 MB, IL 12 MB; 2026-10-24 and 2026-10-27); after H6 about 206 MB (estimate: +222,597 US rows at 164 MB per 1,255,081 rows is +29 MB, +3,250 Israeli rows about +1 MB; no local PostgreSQL, the same load measured on SQLite grew by 16.8% of the Publication 78 load); the whole database: unknown, `load_registry` now prints `pg_database_size` and the register table before and after, and refuses to start within 40 MB of 700 MB | 1 GB per project (writes are blocked above it: volunteers could not log hours); 100 CU-hours a month | 700 MB, or 80 CU-hours in a month | Neon Launch | US$0.35 per GB-month and US$0.106 per CU-hour: about US$11 a month at 2 GB and 100 CU-hours |
| Web (Cloud Run, europe-west1, at most 2 instances) | unknown: read the billing report monthly | 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests a month | 70% of a free allowance, or a 95th-percentile response over 1 s at 2 instances | at most 5 instances; later one warm instance | US$0.000024 per vCPU-second beyond the allowance (about US$0.09 per vCPU-hour); one always-on instance of 1 vCPU and 512 MiB is about US$65 a month at these rates (estimate: idle instances bill differently, confirm) |
| Email (Resend Free, shared with Mekong) | sign-in emails only; volume unknown (Resend dashboard) | 3,000 a month and 100 a day, both projects together | 70 on any day, or 2,000 in a month | Resend Pro | US$20 a month for 50,000 |
| Files (Cloud Storage europe-west1: backups, claim documents, images after E1) | one backup copy a day; claim documents none | none in europe-west1 | 50 GB stored | nothing to change (billed from the first byte) | about US$0.025 per GB-month: 10,000 members with two 300 KB images is about 6 GB, about US$0.15 a month |
| Register search | names 0.77 to 0.91 s, a number 0.44 s (2026-10-27, one client, no trigram index); after H6 the US table is 17.7% larger: measure again after the live load | n/a | a 95th percentile over 1.5 s, or after H6 adds rows | `pg_trgm` GIN index on both name columns | more storage (unknown until measured; it counts toward the 1 GB) |
| Identity checks (Didit) | off | US$10 of credit a month (about 30 checks) | the owner approves a budget | switch on | US$0.33 a check at list |
| Front door | Cloud Run domain mapping (Preview) | n/a | before the public launch (go-live track) | a load balancer | not checked in this session |

Order of magnitude at one million members (estimate, not measured): 10 to 20 GB of database a year (storage about
US$4 to US$7 a month; compute extra), about 300,000 emails a month (Resend Scale, US$350), and Cloud Run beyond its
free allowance. Each step is taken only when its trigger is measured.

### Legal review, continued (2026-10-30; Omer Hanegbi or Omri Siri decide)
19. Identity and age through a provider (ID1; Didit, chosen by the owner on 2026-10-30 and kept switched off until a
    budget): approve before it is built. Facts: the provider processes a document image and a selfie in the EU as a
    processor; we would set its retention to 1 month and delete each session by API right after the outcome; we keep
    only verified, over 18, the date, the provider and its reference (`docs/RESEARCH.md` section 1). Questions: the
    consent wording for the selfie (biometric data under Israel's Amendment 13 and US state biometric laws); whether
    "over 18" may be read from the document without keeping the date of birth; what an in-person check may record
    (the team member, the document type, the outcome); how long the outcome is kept after the account is deleted;
    whether the moments of decision 3 are acceptable; minors stay out until you say otherwise.
20. The mascot and the names (B1; brand non-negotiables in CLAUDE.md). The owner said on 2026-10-30: "I found an image
    online and augmented it with a different (world head)". Known: the interim logo files
    `apps/core/static/core/img/logo-interim.png` and `logo-interim-96.png` entered this repository on 2026-10-12
    (slice A1); the 2017 mock-ups show a logo in the header (`docs/MOCKUPS.md`), whether this figure is unknown.
    Unknown (owner to supply): the original image's address, author and licence; the date it was found; who changed
    the head, when, and with which tool, including any designer, contractor or AI tool; where the Earth image came
    from; any written assignment; the first public use (the 2018 Facebook page is the earliest this repository knows
    of). Searches: `docs/RESEARCH.md` section 4 (no "Better Volunteer" mark found in the US or Israel; similar marks
    listed). Questions: may the current figure be used and registered; if not, what an original figure keeping the
    concept (flying figure, red cape, Earth head, BV monogram) would need; what registering the names and a figure
    would take in the US and Israel, and in which classes. Item 1 stays first.
21. Location at intervals and missed check-out recovery (H4; extends item 5, C7): while checked in with the page open,
    the position is read every 10 minutes, compared with the venue and dropped; each check-in keeps only the counts of
    readings inside, outside and unavailable and the time of the last inside reading; a missed check-out may end at
    that time. Confirm the consent wording, the privacy page section, retention (until the account is deleted, as
    today) and whether hours verified by this rule are a record we may hold.
22. Assisted members (P2): a person without email or smartphone is registered by a team member at the venue after the
    consent text is read aloud and the person confirms aloud that they are 18 or older; the record holds a display
    name, an internal `.invalid` address, the team member, the date and the consent text version; the person cannot
    sign in, so export and deletion go through the nonprofit or staff. Confirm whether this consent record is enough,
    how such a person proves who they are when asking for their data, and what a later helper role (a family member or
    carer acting for the member; not built, owner 2026-10-30) would need.
23. Printed cards and team scans (P1, P2): a printed card's QR does not expire; a signed-in team member of an
    organization where the member joined a day or has hours sees the display name, level and Active; everyone else sees
    only valid or replaced and the level, as at `/v/`. Confirm the lifetime, who may see the name and the card's words.
24. Profile images and avatars (E1, E1b, AV1): images sit in a private bucket in europe-west1, re-encoded without
    metadata, public only on a public profile and reportable; a removed image is deleted after a 7-day soft delete.
    Confirm retention, the report and hide process (E3), what a photo showing another person needs, and that
    the CC0 avatar parts need no attribution (we record it anyway).
25. Status and outdated hours (S1, S2): the level counts current hours (decision 5); hours are never deleted and stay
    in history and export; benefits already granted are never taken back; notices come first. Confirm the wording
    ("outdated hours"), whether the terms of use (item 7) must describe the rule, and whether a level shown to a
    business at `/v/` may fall this way (item 17).
26. Data sources (H6, R1; `docs/RESEARCH.md` section 2): confirm the general data.gov.il licence for the public-benefit
    companies resource, the attribution for the Registrar of Endowments (Creative Commons Attribution), the use of the
    IRS EO BMF, and that the volunteering-coordinators dataset (named people with phone numbers) stays unused; review
    any partner's API terms (Idealist, Points of Light) before an import; paid job listings wait for item 4. H6 is built: see item 34.
27. Hour edits and corrections (H3; extends item 5, C6): a corrected verified entry stays in history marked
    "Corrected", with its trail; the team sees the old and new values. Confirm retention and who may see the versions.
28. Business pledge, Perks near me and Scan (G3, `apps/rewards`, `apps/rewards/data/perks.json`; Omer Hanegbi or Omri Siri
    decide): (a) the pledge terms a business accepts (5% to every Active member, no fee, ended at any time, "the discount is
    your own price reduction; Better Volunteer takes no part in the sale") are my wording: confirm them, whether accepting
    by a tick binds the business, and what the business may say about the discount (item 11). (b) Scan records, per
    redemption, the member (never shown to the business), the time, the discount and an optional purchase total the cashier
    types; the business sees time, discount and total, never who. Confirm what may be kept, for how long, that a member's
    account deletion leaves the row without a person, and that a business's yearly total is not a value per hour (item 14,
    rule 3). (c) A shop's address and pin are public on Perks near me once approved and the pledge is live. (d) One card
    link records once; a team member cannot record their own card; the cashier decides nothing about eligibility beyond
    Active (item 17): confirm that this is enough against staff abuse. (e) "Closest to me" runs in the browser: the member's
    position is never sent (item 5).
29. People you may have met, follow and invites (C12, `apps/social`, `data/social.json`; Omer Hanegbi or Omri Siri
    decide): (a) item 16 held back peer features until it is decided whether volunteers may see who else was at a day.
    The most conservative form is built: off by default; two people appear to each other only when both turned the
    switch on and both had hours verified on the same volunteer day; a card shows a display name (which may be a real
    name) and a fruit level, and a profile link only if that person made their profile public, never an email, a
    nonprofit, a date or a place. Confirm that a tick of the switch is valid consent, the wording beside it, and whether
    a card may ever name the nonprofit or the date. (b) Following is one way and private: the followed person sees a
    number of followers, never names. Rows are kept when someone turns the switch off (they are hidden, not deleted) and
    deleted with either account: confirm retention. (c) An invite is a page link plus `wa.me` and `sms:` links that open
    the person's own apps; no contact upload, and the text holds no name, hours or promise of rewards (item 11). A friend
    who joins in the browser that opened the link is recorded (inviter, friend, time) so the inviter can earn the
    Connector badge (not a material benefit); the inviter sees only a number. The row stays without a person if the friend
    deletes their account: confirm that recording who invited whom is acceptable and its retention, and whether an
    invitation message sent by a member needs any notice. (d) While `BV_INVITE_ONLY` is on, the link does not let an
    uninvited address join: confirm whether a friend invite may ever replace the pilot list.
30. Noted hours sent to a team when its claim is approved (H1, `apps/hours/selfreport.py`; Omer Hanegbi or Omri Siri
    decide): (a) a volunteer's note at a register entry carries a box, "Send to the team when it joins", ticked by default;
    when an administrator approves the nonprofit's claim for that register number, the volunteer's display name, the date,
    the length and the few words they wrote go once to that nonprofit's team as waiting hours, marked "Noted on <date>".
    Confirm that a box ticked by default is valid consent for this, the wording beside it, and whether it must be unticked
    by default. (b) The most conservative rules are built: notes written before H1 were never offered the box and are not
    sent unless their volunteer sends them; an unticked note never moves; nothing is sent to a claim that is only waiting
    or rejected; the team sees the date the note was written and nothing else about it. (c) Hours noted long before the
    claim (up to the limit of 60 days before the note) can reach a team months later: confirm that this is acceptable,
    since the team can only verify what it remembers (owner decision 6, 2026-10-30), and how long an unsent note may
    wait. (d) Notes are kept as they are when a register entry later leaves the register (item 26, H5).
31. Clock times on hours (H2, `apps/hours/clock.py`; Omer Hanegbi or Omri Siri decide; extends item 5): an hour entry now
    keeps when it began and ended and the name of the clock it was told on, besides its date and length (for a check-in,
    the minute it began, from the check-in's own time). The volunteer and the nonprofit's team see them, and "Download my
    data" includes them; nothing else shows them and no position is stored (H4 is the location slice). Confirm that this
    is covered by the notice already given for the hours record and by its retention, and whether the nonprofit's team
    should see the clock times or only the length. Entries made before H2 have no clock times and none was added to them.
32. Rewards page and Donate (D2, G6 groundwork; `apps/rewards`, `data/rewards.json`, `data/levels.json`; Omer Hanegbi or
    Omri Siri decide; extends items 3, 11 and 14). The owner of 2026-11-02 asked for 20 levels, one benefit window per
    level (gift cards, discounts, merchandise discounts, free merchandise, other benefits), locked ones greyed with the
    level's lock, Claim and Donate buttons once unlocked, a switch "Donate my benefits", and a Donate item in the menu.
    Built the most conservative way, as saved choices only (`BenefitChoice`, `DonateSetting`: a member, a level number and
    claim or donate; deleted with the account, in "Download my data"): nothing is reserved, handed over or counted, and
    the page says no business has listed a benefit. (a) May a benefit kind be shown per level before any business has
    agreed to honour it (item 11), and may a gift card be listed as a benefit kind at all (cash equivalent, item 14)?
    (b) "Donate" on a benefit hands a unit to the Community Pool: confirm the wording "no cash value, no tax receipt",
    that a donated benefit may later reach people in need who cannot volunteer, and that a member who donates is not
    treated differently in ranking. (c) The owner also said businesses give "cash": money given to the site is not a
    member benefit and is not built; it needs charitable-solicitation review (item 8) and the entity question (item 13)
    first. (d) The Donate page (`/donate/`, in the menu for everyone) says money cannot be given yet, asks for no card
    or bank detail, and makes no claim about tax status or deductibility; the owner said Better Volunteer is not yet a
    registered charity (the owner wrote "401c3", read as US 501(c)(3) status) and wants to work towards it: confirm what the page may say about
    that and when a payment form may appear. (e) The 20-level ladder moves every member's level number down (30 hours
    was level 3 and is level 2; 2080 hours was level 30 and is level 20); nothing is stored, and no benefit was live.
33. Location consent, the privacy page and what the readings decide (H4, `apps/checkin`, `data/checkin.json` DRAFT; Omer Hanegbi or
    Omri Siri decide; extends items 5 and 21). (a) The consent screen (`/opportunities/<id>/location/`) and the new privacy page
    (`/privacy/`) are my wording: confirm both, that one tap on "Allow location and check in" is valid consent, and what else
    belongs on a privacy notice before public sign-up (the page says the rest "is still being reviewed"). (b) The table
    `LocationConsent` (person, time, wording version) is add-only and deleted with the account; there is no button to take the
    agreement back (a person can say no by choosing "Check in without location", or by switching location off for the site in
    the browser): decide whether a withdrawal must be possible in the app and how it is recorded. (c) Without agreement no
    position is read or kept and the hours go to the team. (d) A reading outside the venue radius during a stay, or none inside
    after the check-in, sends the hours to the team; check-ins keep counts of readings (inside, outside, unusable) and the time
    of the last one inside, never a position: confirm that these counts are acceptable evidence and how long they are kept
    (until the account is deleted, as item 5). (e) A hand-logged entry inside a clean check-in, and a missed check-out ended
    within 10 minutes of the last reading inside, are verified by a named rule with no person: confirm that hours verified this
    way are a record we may hold (item 21). (f) The page reads only while it is open and on screen; a phone that blocks that
    (screen locked) simply gives fewer readings and less to recover.
34. Register coverage (H6, `apps/orgs/registry`; extends items 10 and 26; Omer Hanegbi or Omri Siri decide): (a) IRS EO BMF
    (`docs/RESEARCH.md` section 2; the IRS pages state no licence or use restriction, read 2026-11-03): the file carries a street
    address and an in-care-of person for every organization; the loader reads only the EIN, name, city, state and the codes
    (a test proves no street or care-of text reaches a row), and keeps 222,597 current, deductible, publicly supported 501(c)(3)
    churches and group-ruling subordinates that Publication 78 lacks, labelled "Church" and "Group-ruling subordinate", each
    with an unclaimed page that is noindex until claimed. Confirm the use, that listing a church by its name and city is
    acceptable (churches that never applied are not in the file, and some names carry a person's name), and the two labels.
    (b) Israeli public-benefit companies: the companies resource is from 2023-12-07 and out of date, so the newer amutot list
    decides every status and the older one only says that an entry is a company ("Public-benefit company"); 52 numbers (39
    active) exist only in the older list and are loaded with its status: confirm that they may be shown, or say they stay out.
    Confirm the general data.gov.il licence for this resource (item 10 (d)). (c) Registrar of Endowments: Creative Commons
    Attribution; every endowment page and registry check says "Source: Registrar of Endowments, Ministry of Justice
    (data.gov.il), Creative Commons Attribution", the loader repairs the register's tilde for a quote or comma and reads no
    purpose, funding method or date. Confirm the attribution is enough (a link to the licence, "changes were made"), and that the
    names may be shown: some endowments are named after people. (d) The "Registered nonprofit" badge, "I work here" and hours
    notes now also apply to a church, a subordinate, a company and an endowment (an endowment is not an association):
    confirm the wording for each. The label of the Israeli number box on `/o/new/` still says "amuta"; a company or
    endowment number is accepted and shown as "company number" or "endowment file number". (e) Not used, as in item 26: the
    volunteering-coordinators dataset (named people), GuideStar/Candid, the ProPublica API.
35. Notices and notice email (E4, `apps/notify`, `data/notify.json` DRAFT; Omer Hanegbi or Omri Siri decide; extends item 5): (a) Email consent:
    a member gets an email for each notice kind (hours verified or declined, correction decided, noted hours sent) until they turn
    that kind off at `/settings/notices/`; sign-up asks nothing about it and the notice always stays in the app. Confirm that such a
    message about the member's own hours is a service message that needs no opt-in in the USA and in Israel, and the footer wording.
    Every email links to the choices page (a sign-in is needed there), not to a signed one-click unsubscribe: confirm that is enough.
    (b) What a notice and its email hold: the nonprofit's public name, the length and date of the hours, a link; never the reason a
    team gave, a note's text, a position or another member's name or contact detail. (c) Retention: the notice log is add-only and
    stays until the member deletes their account (it is in Download my data); each notice keeps whether its email was sent, skipped
    or refused, and a daily table counts emails with no person in it. Confirm how long to keep them. (d) The email is written in the
    language the member last signed in or saved their choices in (`Recipient.language`; the account has no language setting).
    (e) Not built, and each needs the owner first: web push (a new VAPID key secret and a production setting) and the digest (a
    scheduled job from the go-live session).
36. Stored images (E1, `apps/media`, `data/media.json` DRAFT; extends item 24; Omer Hanegbi or Omri Siri decide): (a) What is kept: only a
    new JPEG of at most 2048 px made from the picture's pixels; the original upload is never stored and its EXIF (location, camera,
    time), colour profile and comments are not copied. E1b's crop page now tells the member this on screen (item 38): confirm the
    wording. (b) Removing an image deletes its file at once, and the private bucket's 7-day soft delete (set by the go-live session)
    keeps a recoverable copy for 7 days; deleting an account does the same for every file. Confirm 7 days, and that nobody restores a
    deleted image except to answer a legal request. The nightly database backup holds no images. (c) The row stays after a removal
    (kind, size in bytes, created, removed; no picture, no key) until the account is deleted, and "Download my data" lists those rows
    but not the picture (the member has it). Confirm that is enough. (d) Caps per member: 6 kept and 20 sent in 24 hours (DRAFT).
    (e) No virus scan: a file is never opened by us beyond re-encoding it and is never served as anything but image/jpeg.
37. Report and hide (E3a, `apps/safety`, `data/safety.json` DRAFT; extends items 15, 16 and 36; Omer Hanegbi or Omri Siri decide): (a) Who
    sees what: a signed-in member reports a public profile or an image they may see; the reported person is never told who reported;
    staff read the reporter's email in the admin. Confirm that, and whether a reporter must be told the outcome (they are not now). (b)
    The reason list (hateful or violent, harassment or threats, private information, impersonation, sexual or graphic content, spam,
    other) is a draft; confirm it, and whether any case (a child's picture, an illegal image) needs a faster path or a named contact
    point than the admin queue. (c) What the owner is told when staff hide something of theirs: the reason's name only, in the app,
    never the reporter or a staff note, with "a way to reply is not built yet" because the site has no contact path. Confirm the
    wording, and whether an appeal or a reply must exist before a profile photo can be public (an input for E1b).
    (d) Retention: reports, hide lines and the staff notes on them are kept with no end date and are add-only. When the reported
    person deletes their account the reports and hide lines stay with the item link and every free-text note erased; when a reporter
    deletes theirs the reporter link is cleared and the note stays (the note is about the item). Confirm how long to keep them, and
    whether a deleted reporter's note must go too. (e) Staff look at a reported image in the admin only (never at `/images/<key>/`) and
    only an image somebody reported; confirm who on staff may. (f) The daily limit is 10 sends per member, counted even for a send
    about something that is not there (DRAFT). (g) Hiding covers the profile page and its images; the member's name and fruit level
    still show on `/people/` to members who both opted in (item 29): confirm that is enough.
38. Profile photo and banner (E1b, `apps/profiles`; extends items 15, 24, 36 and 37; Omer Hanegbi or Omri Siri decide): (a) The words on the
    crop page (what we keep and drop; removal; public only on a public profile; anyone can report it): the conservative text is built
    in `apps/profiles/templates/profiles/picture.html`; confirm it, and whether a tick box or a notice at the point of upload is
    needed. (b) A photo is public to anyone with the link while the profile is public (a visitor needs no account), is reachable at
    `/images/<key>/` and may be a face: confirm that is acceptable, what a photo showing another person or a child needs, and that
    minors stay out until item 5 is answered (no age is asked; the 18+ self-confirmation of item 15 is all there is). (c) Link preview:
    the photo is the `og:image` of a public profile, so a messaging app or social network that fetches it may keep a copy we cannot
    delete; a private profile never names it. Confirm that is acceptable, or whether the logo should always be used. (d) The photo's alt
    text is the display name (which may be a real name), never an email. (e) The picture is stored at most 640 px (photo) or 1500 px
    (banner) wide, cut on our server from the member's own rectangle; nothing is analysed (no face detection, no filter). (f) Before
    the private bucket is switched on in production, the owner decides item 37's appeal question: nothing is built for it.

## Owner's request of 2026-11-04 (launch readiness; the plan is `docs/LAUNCH.md`)
The owner asked for a waiting list, every item of the audit of 2026-11-04 fixed, every volunteer organisation of Israel and the United States listed in its country's version of the site, Hebrew and English first, Russian and Arabic for Israel, Spanish, Chinese and other major languages for the United States, and a professional site to show businesses, with users and nonprofits easier to bring on. The words are verbatim in `docs/LAUNCH.md`. This work is Phase 0 in `docs/SPRINT.md` and comes before the queue below it; E1b and AV1 follow it.

### Recommended defaults (applied unless the owner changes them; reasons in `docs/LAUNCH.md`)
- D1 One domain and the language prefix; a market (Israel or United States) sets the defaults. Israel: he, en, ru, ar. United States: en, es, zh-hans, then D2.
- D2 Further US languages: Arabic, then Vietnamese and Tagalog, chosen from the waiting list's language answers.
- D3 A language shows in menus, hreflang and the sitemap only when it is 100% translated and natively reviewed; fr, de, pt-br and hi are parked.
- D4 Waiting-list email is double opt-in inside a daily ceiling (DRAFT 30); a separate Resend plan needs a quoted cost.
- D5 Nonprofit sign-up opens before volunteer sign-up, after the legal pack. D6 Unclaimed pages stay `noindex`. D7 The owner names one city per country for the first volunteer release. D8 The ladder stays until the owner decides. D9 Launch readiness before E1b and AV1.

### Slice rows (2026-11-04)
| # | Goal | Main files | Done when | Data safety |
|---|---|---|---|---|
| L1 | Waiting list at `/waitlist/` (`waitlist:join`), the "Stay in touch" part of B3 that the owner's choice of 2026-10-13 waited for: email, door (volunteer, nonprofit or business), country (IL, US or other), language, optional city, optional organisation name and register number, a consent box with a versioned text, a hidden honeypot, no JavaScript; the same on-screen answer for a new and an existing address; one confirmation email with a link (GET shows a button, POST confirms, as the sign-in link does) sent while the day's list ceiling allows (`data/waitlist.json` DRAFT: 30 a day), otherwise the row waits as pending and an admin action sends it; unconfirmed rows are purged after 30 days (DRAFT); `/waitlist/remove/` deletes an address at once with the same answer either way; admin list with filters and counts and an action "Invite selected" that adds the addresses to the existing `Invitation` list; `/join/` and every "by invitation" note offer the list (the address travels in the POST, never in a URL); a public count by door from 25 entries (DRAFT); rate limits use the shared cache once L2 has merged; legal item 39 | apps/waitlist, apps/accounts (join page), apps/pages | a stranger joins, confirms and appears in the admin; a repeated address changes nothing and reveals nothing; over the ceiling no sign-in code is delayed; an invited address can join | additive table, nothing existing altered; removal and the purge touch only waiting-list rows; a person who joins is marked joined and the row goes with the account on deletion |
| L2 | Security hardening, built by session `bv-security`: `ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False`; a shared database cache for the rate limits (Open decision 2, recommended option); the admin login through allauth's `secure_admin_login`; `SECRET_KEY_FALLBACKS` from the environment; the DMARC and staff-password notes in `docs/OPS.md` | config/settings, config/urls.py, apps/accounts, `.github/workflows/deploy.yml` (createcachetable; a go-live file) | an unknown address gets no email and the same screen; the admin needs the normal sign-in; a secret made under an old key still decrypts once the key sits in the fallbacks | additive cache table; no key is rotated |
| L3 | Honest front door: `apps/core/nav.py` shows Explore and Calendar only when the visitor's market has at least 5 upcoming days (DRAFT), Perks only with one pledged business, Donate to visitors only when money works (members keep Donate benefits in the menu); until then the Volunteers door leads to the waiting list ("Tell me when days open near me"); the outcome sentence leads the landing page and the slogan stays; the pilot wording and the placeholder phrases (about 16 in templates on 2026-11-04) are removed; "Request an invitation" replaces Join while sign-up is by invitation; branded, translated 404 and 500 pages (the 500 page needs no database); the `.help` margin bug on `/nonprofits/` fixed; the duplicated brand in page titles removed; footer and header tap targets at least 44 px; the member home activity feed collapses repeated entries | apps/core, apps/pages, apps/home, static/css | on a phone no visitor tab opens an empty page; the Hebrew and English landing pages read as one finished product; `check.py`, `budget.py` and the screenshots at 375 and 1280 px pass | none |
| L4 | Search and share: Open Graph and Twitter tags with a 1200 by 630 image and a description on every public page, canonical links, `robots.txt` (keeps `/admin/`, `/accounts/`, `/settings/` and unclaimed pages out), a sitemap of public pages in live languages only, hreflang for live languages plus x-default, and a redirect from the temporary run.app address to the main address (never for `/health`; passkeys already belong to the main address) | apps/core, apps/pages | the tags are in the HTML of each public page (tests); `robots.txt` and `sitemap.xml` answer 200; run.app answers 301 except `/health` | none |
| L5a | Markets and language gating: `data/markets.json` (IL: he default with he, en, ru, ar; US: en default with en, es, zh-hans; DRAFT) and `data/languages.json` (live or draft per language); the market follows the first explicit choice (a country switch beside the language menu), otherwise the browser's language, remembered in a functional cookie only after a choice; it sets the default country of `/nonprofits/find/`, `/o/new/`, `/hours/new/`, Explore and Perks; menus, hreflang and the sitemap list only live languages and a draft language answers with `noindex`; `check_i18n.py` fails when a live language is below 100%; legal item 40 | apps/core, config/settings, scripts | an Israeli visitor sees the Israeli languages that are live and an Israeli default; a US visitor sees the US ones; a draft language never appears in a menu | none; the catalogues of parked languages stay |
| L5b | Translation waves, each one session plus a native review: 1 Hebrew to 100% (owner action: a native reviewer); 2 Russian and Arabic; 3 Spanish and Simplified Chinese; 4 the other US languages of D2. Each wave first makes `scripts/i18n.py` translate plural forms (Arabic has six, Russian three; plural blocks are skipped today), then `i18n.py todo --lang X`, Haiku drafts through `fill`, `compile`, the reviewer's corrections, a check of the script's fonts against the 120 KB budget (`budget.py`; Chinese on the system font stack) and screenshots of every public page at 375 and 1280 px, right-to-left for he and ar | apps/*/locale, scripts/i18n.py, static/css/fonts.css | the language reads 100% translated and reviewed, then `data/languages.json` marks it live | a reviewer's correction replaces a draft only; no reviewed string is overwritten by a later sweep |
| L6a | Business page and offer: `/businesses/` leads with one offer, the 5% pledge, and a "Become a founding partner" form (the waiting list with door business plus business name, category and city); "How it looks" shows screenshots of Perks, Scan and the member card taken from a seeded database and labelled "Sample"; the four-tier table on `/plans/` is replaced by the founding-partner offer (`data/plans.json` stays, hidden until prices exist); the Rewards and Levels words rewritten without internal terms ("size band", "pool offers open 6 h before other members") and the locked cards folded behind one control; counts shown to businesses are real (listed organisations, waiting-list size) and appear only above a DRAFT floor; legal item 41 | apps/pages, apps/sponsors, apps/rewards | a business owner reads the offer in two minutes on a phone and can submit the partner form; no sample number can be mistaken for a real one | none |
| L6b | Public pages: `/about/` (named people and mission), `/terms/`, a full `/privacy/`, `/contact/` (the address and a form that reaches the founder) and the accessibility statement, each rendered from `data/about.json` and the approved legal texts and hidden (404, out of every menu and the sitemap) until its data and the owner's sign-off exist; legal item 42 | apps/pages | each page appears only when complete; each legal page shows the version and date that Omer Hanegbi or Omri Siri approved | none |
| L7 | Register coverage and directories: browse pages `/nonprofits/<country>/browse/` by state or district then city, 50 to a page, with counts, market-aware and `noindex` (D6); real totals on the landing and nonprofit pages, computed and cached from the loaded registers; a trigram index on register names after a PostgreSQL measurement (US name search took 0.77 to 1.29 s on 2026-11-04); research and licence check of further open lists (US public schools and libraries; Israeli local authorities and schools) in `docs/RESEARCH.md`, loaded only with a source line and a legal item and never a list of named people; the database stays under the 700 MB trigger (219 MB on 2026-11-03); search time measured before and after | apps/orgs, apps/orgs/registry | a visitor reaches any listed organisation in three taps; the totals match the tables; the search time is recorded in the pull request | additive index; a load adds, changes and removes only its own kinds |
| L8a | Nonprofit door: `/nonprofits/` leads with Find your nonprofit (the register fills name, city and number), the real count and Claim; the Hebrew form says amuta and the US form EIN throughout; nonprofit sign-up opens ahead of volunteer sign-up behind `BV_NONPROFIT_OPEN` (a registration still waits for staff approval); a waiting nonprofit sees what happens next and when (staff target 2 working days, DRAFT); recurring volunteer days (weekly or monthly, ending on a date, each day standing alone once made); a staff review screen showing the register evidence beside the claim | apps/orgs, apps/events, apps/pages | a nonprofit finds its page, claims it and posts a weekly day in under 5 minutes in both countries and both languages (a timed walkthrough recorded in the pull request) | recurring days create ordinary days; editing one never rewrites the others |
| L8b | Nonprofit tools worth the effort: an hours report for a date range (CSV with formula-escaped cells; C16 pulled forward) for funders; "Message this day's volunteers" and an automatic reminder the day before (new E4 kinds, in-app always, email within the ceiling; extends item 35); rate limits on sending | apps/hours, apps/events, apps/notify | a coordinator downloads a month's verified hours and reminds a day's volunteers; a volunteer who turned the kind off gets the notice in the app only | add-only notices; the report reads, never writes |
| L9 | Release from the waiting list and open sign-up: an admin action "Invite next N" by country, city and language that sends an invitation with a one-click join link that expires after 14 days (DRAFT), within the email ceiling; sign-up asks an optional city so Explore and a "days open near you" notice (new E4 kind) can work; after joining, the first screen is Pick your first day (market-aware) or the promise to be told; `BV_INVITE_ONLY=0` only after the legal pack and at least 5 upcoming days in the market | apps/waitlist, apps/accounts, apps/home, apps/notify | a batch of invitations produces members who each see a day or a promise; the first verified hour per joined member is counted | additive city field; invitations expire and their rows stay |

### Legal review, continued (2026-11-04; Omer Hanegbi or Omri Siri decide; numbered from 39 because E1b took 38)
39. Waiting list (L1, `apps/waitlist`, `data/waitlist.json` DRAFT; extends item 5): (a) What is kept: email, door, country, language, optional city, optional organisation name and register number, the consent text version and time, the confirmation time; no IP address is stored with an entry (rate limits hold one briefly in the cache). Confirm the consent wording and that one double opt-in confirmation email is enough, in Israel and the United States, to send the invitation later. (b) Retention: unconfirmed entries are purged after 30 days, confirmed entries stay until invited, removed or the person joins (DRAFT); confirm. (c) Anyone may remove an address by typing it, with no email check and the same answer either way; confirm. (d) The public count by door shows no personal data. (e) The honeypot and rate limits are not a CAPTCHA; confirm nothing more is needed.
40. Markets and directories (L5a, L7; extends items 10 and 26): (a) the market choice is kept in a functional cookie after an explicit choice only; confirm no notice is needed. Built as the conservative default in L5a: the cookie `bv_market` holds only `IL` or `US`, is written only by the country switch (a visitor who never presses it gets no cookie, and no CSRF or session cookie from the switch), lasts 180 days (DRAFT, `data/markets.json`), is HTTPS-only, `HttpOnly` and `SameSite=Lax`, and "Use my browser's settings" removes it; with no choice the market is guessed from the browser's language and nothing is stored. Open for Omer Hanegbi or Omri Siri: whether that needs a notice, and whether 180 days is acceptable. (b) Browse pages list public register names by state and city, `noindex`, with the register's source line; confirm. (c) New open lists (US public schools and libraries; Israeli local authorities and schools) enter only after a licence line in `docs/RESEARCH.md` and your answer.
41. Business pages (L6a; extends items 7 and 12): the founding-partner wording, the "Sample" labelling of screenshots taken from a seeded database and the real counts shown to businesses; confirm none of it reads as a promise of customers or volunteers.
42. Public pages (L6b; extends items 5, 7 and 13): a privacy notice that covers email, name, hours, reviews, ratings, endorsements, proof documents, notices, images, logs and the processors (Google Cloud, Neon, Resend, OpenFreeMap, Cloudflare DNS); terms of use including rewards and the pool; an accessibility statement for Israel; the contact and entity details. Each page stays hidden until approved.
43. Visit counter (analytics slice, `apps/core/analytics.py`, `data/analytics.json` DRAFT; extends items 5 and 42; Omer Hanegbi or Omri Siri decide): (a) What leaves the browser: on a fixed list of public pages, and only for a visitor who is not signed in, GoatCounter receives the page's own address (language and page, never a query string), the page title, the screen width and, when the visit came from another website, that website's address without its query string; our own pages' addresses are never sent as a referrer. As with any request, it also receives the visitor's IP address and browser headers, which its policy says it uses to find the country, browser and system and does not store. It never loads on sign-in, member-card, invitation, waiting-list confirm and remove, hours, settings, organisation or any signed-in page. (b) The processor: GoatCounter is operated by an individual in Ireland and, by its privacy policy (8 June 2025), keeps data on servers in Finland and Germany; it is not yet in the processors list of item 42. Confirm whether an agreement is needed and how the notice should name it. `/privacy/` now carries one sentence that repeats only what GoatCounter says about itself (no IP address stored, no cookie). (c) Consent: GoatCounter's own page says a consent notice is probably not needed, that this is not legal advice and that a lawyer should be consulted; confirm for Israel, the United States and visitors in the EU. (d) The free plan: its terms (16 January 2020) say it is free for reasonable public use, a small or medium business included; confirm that fits a project whose rewards are funded by businesses, and whether a paid plan or a copy we run ourselves is wanted. Nothing was signed up for or paid by us, and it stays free until you approve a quoted cost. (e) The account's own settings (individual pageviews are off by default; how long the free plan keeps data) are in the owner's dashboard, which we did not open; check them. (f) The counter is on once this slice is merged (the owner's choice), with this item open, as with the image bucket; `enabled` set to false in `data/analytics.json` switches it off with no code change.
44. Hebrew wording (L5b wave 1, `apps/*/locale/he`; extends items 5, 7, 13, 24 and 42; Omri Siri or Omer Hanegbi decide): every Hebrew text is a machine draft (Haiku, no native review) and Hebrew stays a draft language: reachable at `/he/` with `noindex`, in no menu, hreflang or sitemap, until the owner's native reviewer has read it and `reviewed_on` is set. Confirm before it goes live that a Hebrew reader who can judge legal text has checked that the Hebrew says what the English says in: (a) the location consent screen and the privacy page, including the GoatCounter sentence (`checkin`, `pages`); (b) the waiting list's consent and removal wording (`waitlist`); (c) "I accept the 5% pledge terms above." and the lines saying a benefit has no cash value and gives no tax receipt (`rewards`); (d) what is kept and for how long for proof documents and pictures (`orgs`, `profiles`); (e) the report and hide wording (`safety`). Also say whether a Hebrew text may be live while the English legal pages of item 42 are not yet approved. Built as the most conservative option: Hebrew is not live and `reviewed_on` is not set; nothing here was decided by the build session.
