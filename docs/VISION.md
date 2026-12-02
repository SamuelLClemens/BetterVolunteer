# Better Volunteer - vision and product spec (founder's direction of 2026-10-25)

Read only the section a slice names. Where this file changes an earlier draft, it says so. Legal
answers come from Omer Hanegbi or Omri Siri (`docs/PLAN.md`, Legal review); this file records the
most conservative design, never legal advice.

## 1. The idea
Better Volunteer turns verified volunteer time into purchasing power. It gathers the scattered
volunteer world (nonprofits, volunteers, businesses, sponsors) into one mosaic, opens volunteering
to people who cannot afford to give time for free, and builds a bridge between the nonprofit and
for-profit worlds.
- Analogy: what verified-group discounts (military, teachers and students through ID.me or
  UNiDAYS) and frequent-flyer status do for their members, Better Volunteer does for people who
  give their time. The business already understands the offer; only the group is new.
- Precedent: Tempo Time Credits (UK) has run for more than a decade: an hour of volunteering earns
  a credit spent at partner venues, funded with local authorities. It shows the model reaches
  low-income communities.
- The test for every slice: does it help a stretched parent, a returning citizen, a coordinator
  or a local business owner (section 2)? If it helps none of them, it is not the next slice.

## 2. Who it is for
- P1 The stretched parent: underemployed, phone only, little spare time, may receive public
  benefits. Needs short shifts near home, family-friendly days, benefits usable on groceries,
  children's shoes and school supplies, and a benefits-safe mode (section 8).
- P2 The returning citizen: recently released from prison, finds paid work hard to get. Needs a
  dignified profile with no label, verified hours that read like a work record, coordinator
  recommendations and skill endorsements, and benefits that help make ends meet.
- P3 The coordinator: overloaded nonprofit staff. Needs one-tap verification (or none, through
  the geofence), reliable volunteers, and free tools that replace spreadsheets.
- P4 The local business owner: wants foot traffic and goodwill for little effort. Needs a
  two-minute sign-up, no app, no fee for the base pledge, and a visible return.
- P5 The corporate lead (B2B): needs employee volunteer days, sponsorship visibility and impact
  reports.
- P6 The everyday volunteer: wants to find, track, show and be thanked.

## 3. The value model (founder's rules, 2026-10-25)
Volunteers
- Joining is free; everyone who joins is a Better Volunteer.
- Active member: at least 8 verified hours in the last 365 days. Active members receive the base
  member discount (5%) at every participating business. Status renews on a rolling window.
- Levels (20 fruits, `data/levels.json`) count current verified hours (owner, 2026-10-30: see Current and outdated
  hours below; until S1 ships they count all verified hours). Hours themselves are never lost. Higher
  levels unlock more from the benefit pool: earlier access, larger offers, higher monthly caps.
- Every benefit offers "Donate instead" beside "Claim" (founder, 2026-10-24: donating comes first).
Businesses
- Base pledge: 5% to every Active member. No fee, no app: the cashier scans or types the member
  card (`/v/`, built in C9). This pledge is the whole commitment.
- More: offers into the benefit pool: higher discounts, gift cards, merchandise, services and
  sponsored volunteer days. Restaurants: meals and dining credit. Hotels: room nights and gift
  cards. Airlines: flights, upgrades and lounge passes, issued as the airline's own certificates.
- B2C businesses give goods, offers and sponsored days. B2B businesses sponsor volunteer days and
  buy B2C offers through Better Volunteer at a B2B price to fund the pool (slice G8).
Nonprofits
- The core is free for good. Every officially registered nonprofit is pre-listed from the official
  registers and claimed by its own staff (slice G1). A coordinator verifies hours, or the venue
  geofence does; nonprofits endorse volunteers; volunteers review nonprofits and coordinators.
Change to the earlier draft: `data/rewards.json` (5% rising to 25% by level) becomes a flat 5% base
plus level-weighted access to the pool. Businesses rarely commit to 25%; a flat base keeps the
buy-in low. Slice G2 rewrote the file on 2026-10-27 with the recommended option of section 15 applied (the founder may still reverse it).

Current and outdated hours (owner, 2026-10-30; slices S1 and S2; values DRAFT in `data/status.json`)
- Hours are never deleted. Each verified hour is current or outdated, computed on every read from the day it was
  worked; nothing is moved or rewritten (the owner: "hours stay but moved to an outdated hour bucket").
- While a member is Active (8 verified hours in the last 365 days), every hour stays current, with no time limit.
- After Active ends: an Apple member keeps Apple 6 more months (18 months after the hours), then returns to Better
  Volunteer with no fruit; a member above Apple keeps the full level 2 more years (3 years after the last hours), then
  current hours fall evenly, oldest first, to none 4 years after Active ended (5 years after the last hours).
- Coming back: 8 verified hours make the member Active again and stop the fade; hours already outdated stay outdated,
  in history and export.
- The level counts current hours; Active works as before; history, profile, card and export show current and outdated
  hours side by side; benefits already granted are never taken back.
- Notices (E4, S2) come first, and nothing outdates before `effective_from`: encouraging, specific, one action ("8
  hours before 1 March keeps your Mango"), never shaming, with an opt-out. A returning member reads "Welcome back. Your
  <N> hours stay in your history."
- Timelines (S1's tests; months, because the exact day follows the 365-day rule): T1 steady, 4 h a month from January
  2027: never loses an hour, Lemon (480 h) in 2037, all current. T2 stops at Mango (690 h, last hours in March 2028):
  Active ends in March 2029 ("Your Mango is safe until March 2031"), the fade starts in March 2031, Honeydew (345 h
  current) in March 2032, no fruit in March 2033, and the history still shows 690 h. T3 is T2 returning in March 2032:
  345 h current and 345 h outdated; 8 hours later 353 h are current (Honeydew), 698 h in all. Apple: 8 h in June 2027,
  a notice in June 2028 ("8 hours before December keeps your Apple"), no fruit in December 2028.

## 4. The benefit engine (the backend at the heart of it)
Goal: every unit a business gives reaches a member who will use it, near where they can use it,
paced so the budget lasts, fair across members, and fully accounted for.
- Objects: Offer (kind, units, value per unit, area, minimum level, categories, start and end,
  per-member limit, terms, approval state); Reservation (a unit held for one member, with expiry);
  Redemption; Donation; LedgerEntry (append-only: released, reserved, claimed, redeemed, expired,
  donated, returned; units, value, currency, actor, time). Balances are always derived from the
  ledger; a test replays the ledger and compares.
- Eligibility gate: Active status; level at least the offer's minimum; the member's home area or
  last volunteer area inside the offer's area; per-member and per-month caps; benefits-safe mode
  hides cash-equivalent offers; hours under review do not count.
- Ranking (deterministic, never random): declared interests and past claims; level (higher
  levels get an early-access window, such as 48 hours); hours in the last 90 days; fewer benefits
  received in the last 90 days ranks higher (fairness); distance. Community Pool units go first to
  members with partner-nominated priority (section 8).
- Pacing: an offer releases units at roughly remaining units divided by remaining days, so a
  budget does not vanish on day one. Unclaimed reservations expire after 72 hours and return to
  the pool. Claimed but unredeemed units return to the business at expiry; Better Volunteer
  never keeps breakage.
- Integrity: no over-allocation under concurrent claims (`select_for_update` plus a database
  constraint); benefits are withheld while the member's hours are under review; voided hours
  recompute level and Active status.
- Where offers appear: "For you" on the Rewards page; "A thank-you near you" on member home; after
  check-out ("you just unlocked..."); on an opportunity page next to nearby businesses; at most two
  offer notifications a week.
- Reports: each business sees units released, claimed, redeemed and donated, and members reached,
  aggregated with at least 10 members per cell; never a name or a need flag.

## 5. Trust: verification, reviews and endorsements
- Verification: location (C7), rotating QR (C7), coordinator queue (C6), kiosk (C15). Hours at an
  unclaimed nonprofit are self-reported: visible to the volunteer, worth nothing toward level,
  Active status or benefits until the nonprofit is claimed and a coordinator verifies them.
- Reviews of nonprofits: only people with verified hours there may review (a "verified
  volunteer" mark); stars plus aspects (impact, organisation, safety, coordinator) and text; the
  nonprofit may reply once in public; report button; staff can hide. Nobody is rewarded for a
  review, and negative reviews are never suppressed.
- Coordinator ratings: private to the coordinator and the nonprofit's owners; public only as a
  nonprofit-level approval share once at least 5 ratings exist (as Glassdoor shows a CEO rating).
  Conservative default; legal item 6.
- Endorsements (LinkedIn pattern): skills endorsed by coordinators and teammates who share
  verified hours with the person; written recommendations go public only after the volunteer
  accepts them (C8 rule).
- Fraud signals beyond C7: one coordinator verifying large hours for the same small group;
  sudden jumps before a high-value offer; many accounts on one device. Flags send hours to review.

## 6. Community and growth
- People you met: after a shared verified day, opt-in suggestions both ways (C12).
- Invite: WhatsApp (`https://wa.me/?text=`), text message (`sms:?&body=`), email, and the Web
  Share API where present; never a contact-book upload. The inviter earns a badge, not a
  material benefit.
- Claim loops: a volunteer who logs hours at an unclaimed nonprofit invites its coordinator; a
  member asks a favourite shop to join with a ready message and a printable flyer page.
- Feed with impact moments (E2); "Year in volunteering" (E6). Changed 2026-11-24: the feed is a calm
  list that ends (`docs/MASTER-PLAN.md` section 20).

## 7. Contributions profile (Google Maps Local Guides pattern)
- Header: name, fruit badge, level, Active status and a thermometer to the next fruit (a wide
  horizontal bar on the profile, a compact bar on home and the card) with "N h to <next fruit>".
- Stat tiles: verified hours, volunteer days, nonprofits, causes, reviews written, endorsements,
  people invited, benefits donated. No tile gives an hour a money value (guardrail 3; owner's
  ruling of 2026-11-30, `docs/PLAN.md` item 554).
- Badges per contribution type in tiers (data file `data/badges.json`, DRAFT): regular (four
  weeks in a row), first responder (disaster days), mentor, connector (invites), giver
  (donated benefits), reviewer.
- Impact lines: "your reviews were read N times", "your donated benefits helped N members".
- Share card (link preview), LinkedIn "Add to profile", printable record (C11).
- No inline styles under the strict CSP: the thermometer's geometry is computed in Python and
  written as SVG attributes, or drawn with `<progress>`/`<meter>`.

## 8. Pathways: references, fresh starts and benefits-safe mode
- Reference-ready record: verified hours, reliability (attended out of signed up),
  endorsements, accepted recommendations and a verifiable service record (C11, G11).
- The member decides who sees it: a share link with an expiry. There is no employer search and
  records are never sold, which keeps Better Volunteer out of consumer-report territory.
  Changed 2026-11-24 (owner: "the same way it works in linkedin"): members may opt in to be found by verified
  employers (TL1, built OFF until item 147); ratings, flags and reliability never reach an employer, and records are
  still never sold (`docs/MASTER-PLAN.md` section 21).
- No criminal-history field, label or filter exists anywhere. Reentry, workforce and family
  service organisations join as ordinary nonprofits with an optional "referral partner" role:
  with the member's consent they may nominate the member for Community Pool priority for six
  months. Only the flag, the partner and the expiry are stored; never a reason.
- Benefits-safe mode (member setting, default off, never asks why): shows discounts and in-kind
  goods only, never cash-equivalent gift cards, with a plain note that some public benefit
  programmes may count gift cards as income.

## 9. Design direction: modern, smooth and sleek (slice B2, version 2)
Constraints: no Node and no build step; strict CSP (no inline style or script); logical CSS
properties; 10 languages with RTL; light and dark; WCAG 2.2 AA. Brand non-negotiables in
CLAUDE.md stay (logo, crowd hero, "Amplify Your Altruism").
- Type: self-hosted variable woff2 fonts split by `unicode-range`: Inter (Latin, Cyrillic), Noto
  Sans Hebrew, Noto Sans Arabic, Noto Sans Devanagari; Chinese stays on system fonts (OFL fonts).
- Colour: tokens in OKLCH with sRGB fallbacks; a calmer neutral scale; teal primary; role colours
  (volunteer teal, nonprofit pink, business blue); fruit colours unchanged.
- Surfaces: 20 px card radius, hairline borders, two elevation steps, a frosted top bar
  (`backdrop-filter` with a solid fallback); bento-grid home and dashboards with container queries.
- Motion: cross-document View Transitions (`@view-transition { navigation: auto; }`) for smooth
  page changes with no JavaScript; CSS scroll-driven reveals; the thermometer fill animates with
  `@property`; all motion off under `prefers-reduced-motion`.
- Interaction without JavaScript: Popover API for menus and sheets, `<details>` for disclosure,
  `:has()` for state styling. One self-hosted SVG icon sprite (Lucide, ISC licence).
- Landing (measured on the live site, 2026-10-25, 1280 px): the hero fills the first screen;
  shorten it, put the crowd under a teal duotone, keep the three doors above the fold at 375 px,
  and fill the empty band under "Join the revolution" with the invite or Stay-in-touch action.
- Levels page (same date): a long list then; made a fruit path of 20 cards (three across at
  1280 px, one at 375 px) with the member's place marked. The Rewards page (2026-11-02) opens with Donate your
  benefits, then the same 20 levels as a dotted path, each with one benefit: locked and greyed with a lock in the level
  colour, or unlocked with Claim and Donate buttons.
- Budgets: LCP under 2.0 s on a mid-range phone over 4G, CLS under 0.05, page JavaScript under
  30 KB, fonts under 120 KB per script. A staff-only `/styleguide/` renders every component in
  light, dark, LTR and RTL, and `scripts/shot.py` captures it.

Design brief v3 (the owner's words of 2026-10-30; slices B6 and B7)
- The owner: "far more modern and fun and professional and light and like facebook meets linkedin and groupon meets
  diners club a place where people feel safe and can connect with other volunteers, find volunteering ops and do it
  all in a safe and fun way".
- What each reference lends: Facebook, people first (banner and round photo, a feed of real moments, friendly empty
  states); LinkedIn, credibility (verified hours, endorsements, a profile that reads like a record: C10 and C8 are
  built, C12 and E2 are queued); Groupon, offers clear at a glance (one large benefit line, plain terms, Claim beside
  Donate instead, no amounts until legal items 11 and 12); Diners Club, a card and status that feel premium (deep
  surfaces, fine lines, the fruit colour as the card's accent, calm motion).
- The mascot is a guide in empty states, first steps and celebrations (motion off under `prefers-reduced-motion`).
  Until legal item 20 is answered it appears only on staff-only mock-ups, in no new public place. Changed 2026-11-24:
  the owner chose to use it now as a replaceable kit (`docs/MASTER-PLAN.md` section 22).
- Three directions (B6), the same five screens each (profile with banner and photo, member home with feed,
  opportunities, offers, member card) at 375 and 1280 px in light and dark:
  A. Bright community: white and warm-grey canvas, teal primary, coral accents, round photos, generous space, soft
     cards; closest to Facebook and LinkedIn.
  B. Premium status: light pages with deep navy surfaces kept for the card, status and offers, hairline borders,
     larger numerals, the fruit colour as accent; closest to Diners Club and an airline status page.
  C. Playful light: pastel role colours, larger radii, illustrated avatars (AV1) and the mascot slot in headers, bold
     offer tiles; closest to Groupon, with a friendly tone.
- Kept from version 2: no Node and no build step, strict CSP, logical properties, RTL, WCAG 2.2 AA (contrast measured
  by tests), light and dark, the budgets above, one primary action per screen, pages that work without JavaScript.
- Older adults and paper: body text at least 18 px on the card and print pages, tap targets at least 44 px, nothing
  carried by colour alone, plain words.
- Ask the owner before changing a brand non-negotiable in CLAUDE.md (the logo, the dark crowd hero, "Amplify Your
  Altruism"); a direction may show another hero only as an option.

## 10. Competitor parity (features rivals already offer, and where they land)
| Rival | Feature they have | Slice |
|---|---|---|
| Idealist (with VolunteerMatch), Ruach Tova (Israel), JustServe | national listings, remote filter, cause and skill search | C5 (built), C17 |
| Galaxy Digital, Bloomerang Volunteer, VolunteerHub | shifts, roles, waitlists, kiosk check-in, hour tracking, exports | C13, C15, C16, C6 (built) |
| Golden, SignUpGenius | slot sign-ups, reminders, waivers, group sign-ups | C13, C14, E4 |
| Better Impact, Rosterfy | onboarding, qualifications, recognition and rewards | C14, C10, G5 |
| GivePulse, x2VOL | supervisor-verified hours for school and court letters, impact surveys | C6 (built), C11, G11 |
| Catchafire | skills-based and remote projects | C17 |
| Benevity, Deed, POINT Pro | employee volunteering, team challenges, volunteer grants, ESG reports | D5, G8, G9 |
| Tempo Time Credits | an hour earns value spent at partner venues | G2 to G7 |
| ID.me, UNiDAYS | verified-group discounts honoured at checkout | G2, G3 |
| Google Maps Local Guides | points, levels, badges, contribution stats, view counts | C9 (built), C10 |
| LinkedIn | skill endorsements, recommendations, volunteer experience | C8, C10 |
| Glassdoor | verified reviews of an organisation and its leader | C8 |
| Galaxy Digital, VolunteerMatch | embeddable listings on the nonprofit's own site | G10 |
Left out on purpose (PLAN.md): background checks (paid per check), donations of money (not in v1).

## 11. Legal and tax design guardrails (questions for Omer Hanegbi or Omri Siri)
Nobody can promise that a product has no legal issues at all. The build takes the most
conservative option below and records every open question in PLAN.md, Legal review item 14.
- The frequent-flyer comparison holds only in part. Rewards earned by buying are generally
  treated as a reduction of the price, not income (the IRS also announced in 2002 that it would not
  tax frequent-flyer miles from business travel). A benefit received because someone performed
  service is not a purchase rebate; it may be income to the volunteer, and gift cards are cash
  equivalents (a 2014 US Tax Court case taxed an airline ticket bought with points that a bank gave
  for opening an account). These are illustrations for counsel to confirm, not conclusions.
1. Order of benefit forms: a discount at the moment of purchase first; in-kind goods or services
   second; cash-equivalent gift cards last, capped per member per year.
2. Value ledger: record the fair market value of every grant and keep per-member yearly totals
   per country, with a configurable yearly cap for cash equivalents that counsel sets (US
   information-return thresholds; Israeli rules on benefits in kind).
3. Volunteer status: benefits come from businesses through Better Volunteer, never from the
   nonprofit served; no value per hour ("X dollars of benefit per hour" never appears); levels
   are status tiers. Volunteer days are hosted only by nonprofits and public agencies, never by a
   for-profit company (US labour law does not allow unpaid volunteering for a for-profit).
4. No chance: allocation follows rules and ranking; no draws, raffles or lucky winners
   (lottery and sweepstakes laws).
5. No currency: no points, balances, cash-out or member-to-member transfer, except donation to
   the Community Pool (stored-value, money-transmission and unclaimed-property rules).
6. Every voucher states its issuer, value, expiry and terms; unredeemed units return to the
   business and never become Better Volunteer revenue (gift-card and voucher laws).
7. Reviews follow the US FTC rule on consumer reviews (16 CFR Part 465: no incentives for
   reviews, no suppression of negative ones); report, reply and moderation also answer Israeli
   defamation law.
8. References are shared by the member only; no employer search and no sale of records (US Fair
   Credit Reporting Act). No criminal-history data at all.
9. Sponsored-day wording and any "a purchase helps a charity" claim can trigger
   commercial co-venturer registration in several US states: wording goes to review.
10. Public benefits: benefits-safe mode and a plain-words notice (section 8).
11. Privacy: the priority flag is sensitive (opt-in, minimal, expiring, never shown to
    businesses); business reports aggregate at least 10 members per cell.
12. Airline and hotel benefits are the business's own certificates under its own programme
    terms; Better Volunteer never resells miles or points.
13. Entity: whether Better Volunteer runs as a nonprofit, a for-profit or a hybrid changes how
    sponsorships and donated benefits are taxed. This is the first question for counsel.

## 12. Revenue (so the network lasts)
Business plans (D1, prices empty); corporate employee volunteering (D5: the largest proven market
in this field, served by Benevity and Deed); a B2B offer marketplace margin (G8); affiliate
commission on online offers (the UNiDAYS model, later); city and foundation partnerships (the Tempo
model; workforce and reentry funders). The nonprofit core stays free. Money is agreed and invoiced
outside the site until card payments are reviewed (owner decision, 2026-10-25).

## 13. Roadmap (G slices are new; the others exist in PLAN.md and gain the scope named here)
Phase 1, pilot-ready value (one city in Israel, one in the US): B2 v2 (section 9) · C10 with the
contributions profile and thermometer (7) · C8 with reviews, coordinator ratings and endorsements
(5) · G1 · G2 · G3 · C12 with WhatsApp and text invites (6) · E4 email notifications.
Phase 2, the benefit engine: G4 · G5 · D3 vouchers · G6 · G9.
Phase 3, parity and growth: C13 · C14 · C15 · C16 · C17 · G10 · C11 · G11 · E3 · E2 · D5 · G8 ·
D6 · E6 · F1. Phase 4, launch: T1 · T2 · F2 · F3.

| # | Goal | Main files | Done when |
|---|---|---|---|
| G1 | Claimable nonprofit pages: every loaded register entry has an unclaimed page (name, city, "Unclaimed", `noindex`); search; "I work here" opens the C3 claim; churches and public agencies (schools, libraries, parks) claim with a document; volunteers log self-reported hours there and invite the coordinator | apps/orgs | an unclaimed page is found by search; its claim reaches the admin; its self-reported hours count toward nothing until verified |
| G2 | Active membership and the base discount: Active = 8 verified h in 365 days; card and `/v/` show Active or Not active (still no name); home shows "N h to Active"; `rewards.json` rewritten as base 5% plus level access (founder confirms) | apps/levels, apps/rewards, data/rewards.json | 8 h inside the window shows Active; older hours do not; `/v/` says Not active for a lapsed member |
| G3 | Business pledge in two minutes: pledge screen (category, address, the 5% terms, accept) after C2 registration; Perks near me (map and list); Scan records a redemption with an optional amount; replaces the rest of D2 and the perks part of D6 | apps/rewards, apps/sponsors | a pledged business shows on Perks inside its radius; scanning an Active card records one redemption; an inactive card is refused |
| G4 | Offer inventory: kinds (discount, gift card, item, service, room night, flight or upgrade, sponsored day), units, value per unit, area, minimum level, categories, dates, per-member limit, terms; staff approval before release | apps/benefits | an offer of 10 units never releases an 11th; an offer outside its dates never shows |
| G5 | Allocation engine and ledger (section 4) with the "For you" surfaces | apps/benefits | tests prove: no over-allocation under concurrent claims, pacing near budget per day, expired reservations return, a capped member gets nothing, benefits-safe members never see gift cards, ledger replay equals balances |
| G6 | Donate and the Community Pool (replaces D4): Donate on every benefit; donated units go to the pool; pool units reach partner-nominated members first, then the normal ranking | apps/benefits | a donated unit is reserved for a priority member before anyone else; the donor sees "your donation helped a member" |
| G8 | B2B: sponsor a volunteer day (sponsor shown on the day, team sign-ups) and buy B2C offers at a B2B price into the pool (invoiced outside the site) | apps/sponsors, apps/benefits | a sponsored day names its sponsor; a purchased bundle adds units with sponsor attribution |
| G9 | Business impact report: released, claimed, redeemed, donated, members reached (at least 10 per cell), verified hours thanked; printable and CSV (formula-escaped) | apps/benefits | totals match the ledger; a cell under 10 members is hidden |
| G10 | Embeddable opportunities: one `<iframe>` per nonprofit with its open days and Join links; `frame-ancestors` opened for that route only | apps/events | it renders inside a plain HTML page on another origin; every other route still refuses framing |
| G11 | Reference-ready record: share link with expiry, reliability rate, accepted recommendations, printable page; builds on C8 and C11 | apps/profiles, apps/credentials | an expired link shows nothing; a hidden recommendation never appears |

The owner's requests of 2026-10-30 add H1 to H6, P1 to P3, B6, B7, E3a, AV1, ID1, S1, S2 and R1 and widen E1 and E4
(rows in `docs/PLAN.md`); `docs/SPRINT.md` places them after G3 and C12 (owner, 2026-10-30).

## 14. Success measures (pilot, per city, after six months)
20 claimed nonprofits; 50 pledged businesses; 500 Active members; at least 70% of hours verified
automatically; median verification under 24 hours; 30% of Active members claim or donate a benefit
each month; fraud flags under 2% of hours; at least five P1 and five P2 members interviewed.

## 15. Open founder decisions (asked at the slice that needs them, recommended option first)
1. G2: flat 5% base plus pool access replaces the 5% to 25% tiers (recommended: yes). Applied 2026-10-27: the recommended option, because the founder answered "go" while it was open; G2 rewrote `data/rewards.json` (still DRAFT).
2. C8: coordinator ratings private with a public aggregate from 5 ratings (recommended), or public.
3. G1: unclaimed pages `noindex` until claimed (recommended), or indexed. Decided 2026-10-27: noindex until claimed.
4. C12: invite reward is a badge only (recommended), or a material benefit (needs legal review).
5. Pilot cities: one in Israel and one in the US (founder names them).
6. Entity type: for counsel (section 11, item 13).
7. B6: which design direction (the owner picks from the screenshots at the end of B6).
8. ID1: a budget for identity checks (Didit, about US$0.33 a check); until then the switch stays off (owner, 2026-10-30).
9. B1 and the mascot: wait for legal item 20 (the owner's statement of 2026-10-30). Changed 2026-11-24: TR2 starts
   now on the owner's decision (`docs/MASTER-PLAN.md` section 22).
