# Launch readiness: from an invitation-only pilot to a site that businesses will back

Written 2026-11-04 from the owner's request (below, verbatim) and the critical audit of the live site at `main` e32eeb5 (PR 72).
This plan comes before the rest of the queue in `docs/SPRINT.md`. Slice rows (L1 to L9) are in `docs/PLAN.md`, section "Owner's request of 2026-11-04".
Status: DRAFT. A decision marked "recommended" applies until the owner changes it. Legal questions go to Omer Hanegbi or Omri Siri.

## The owner's words (verbatim, 2026-11-04)
> i want to make a waiting list that people can join sign up to and i want to fix all the things on the list here and I want to make the site have all the volunteer orgs in israel and usa listed in their versions of the site and I want to get the site in hebrew and english mostly as these are the countries it will be used in but in the usa it also needs spanish and chinese and some other major spoken languages there and in israel it will need russian and arabic as well, but the site needs to get fixed and made professional so that I can bring it to the businesses for their buy in. the users and the nonprofits shouild be easier to get on board.

## Goal and the order that follows from it
Businesses fund the rewards, so the site must look complete and honest to a business owner before it has many volunteers. A volunteer needs a day to join, a nonprofit needs a reason to post one, and a business needs volunteers to reach. The order is therefore: make the site safe and honest, show the real size of the listing, bring nonprofits in first (every registration already waits for staff approval), keep volunteers on the waiting list until days exist near them, then release the list in batches by city and language.

| Milestone | Slices | Done when |
|---|---|---|
| M1 Business-ready | L2, L1, L3, L4, L5a, L5b wave 1, L6a | A business owner opening the site on a phone finds no empty section and no placeholder wording, a working waiting list, complete Hebrew and English, one clear 5% offer with a founding-partner form, link previews, and no High finding of the audit still open |
| M2 Nonprofits in | L7, L8a, L8b (L6b as its data arrives) | A nonprofit in either country finds its page, claims it and posts a day without help; staff answer a claim within 2 working days (DRAFT) |
| M3 Volunteers in | L9, the legal pack, L5b waves 2 to 4 | Invited batches from the waiting list join and see a day or a promise to be told; `BV_INVITE_ONLY` can be set to 0 |

## Where each audit finding goes
| Finding (2026-11-04) | Slice |
|---|---|
| 1 Empty marketplace (Explore, Calendar, Perks, Donate) | L3 hides empty sections; L8a and L8b bring days in; L9 releases volunteers |
| 2 Invitation wall, no waiting list, no contact | L1; the contact page is L6b |
| 3 Sign-in form emails any address (shared Resend allowance) | L2 (session `bv-security`) |
| 4 Admin password-only; secret key cannot rotate; no DMARC | L2; the DMARC record is an owner action |
| 5 Ten languages advertised, Hebrew 25% and the others 10% translated | L5a and L5b |
| 6 No terms, About page or contact; privacy covers location only | L6b and the legal pack |
| 7 No link previews, robots.txt, sitemap or canonical tags; run.app duplicate | L4 |
| 8 The message and the two competing header buttons | L3 and L6a |
| 9 Levels, rewards and plans hard to read | L6a (copy only); the ladder is decision D8 |
| 10 Long signed-in pages; nonprofits lack reports and messaging | L3 (placeholders, feed), L8b |
| 11 Smaller defects: `.help` margin bug, default error pages, duplicate title, tap targets, slow-4G LCP, capacity | L3; a warm instance is an owner action |

## Recommended defaults (apply unless the owner changes them)
- D1 Country versions. One domain; the language prefix stays (`/he/`, `/en/`); a market (Israel or United States) sets the defaults. Israel: he (default), en, ru, ar. United States: en (default), es, zh-hans, then D2. Separate country paths would double the pages with no benefit yet.
  Owner, 2026-11-06 (answering L3's open questions): there are two versions of the site, Israel and the United States; the visitor's location decides which one they see, the default when it is not known is the United States, the visitor can always choose and can pick a place when location cannot be shared; benefits, volunteer days and nonprofits all follow the market (every registered United States nonprofit in the US version, every Israeli registered nonprofit in the Israeli one). L3 reads the market through `apps/core/launch.py:market_of` (the `bv_market` cookie, else the United States); L5a builds the switch, the location step and the per-market content on that. Also asked: can the site find volunteer days that nonprofits have not posted, and take them from sites that publish them into our calendar? Not decided: a research and licence slice (feeds, partner terms, a legal item) must answer it first.
- D2 Further US languages. Arabic first (already planned for Israel, so no new work), then Vietnamese and Tagalog, chosen from the language answers on the waiting list. Chinese starts as Simplified; Traditional follows if the list asks. No language goes live before D3.
- D3 Language gating. A language appears in menus, hreflang and the sitemap only when `data/languages.json` marks it live (100% translated and reviewed by a native speaker). Other languages stay reachable by URL with `noindex`. fr, de, pt-br and hi are parked; their catalogues stay. One exception (owner, 2026-11-13: the Israeli site should read Hebrew unless the visitor picks English): on the Israeli deploy (`BV_COUNTRY=IL`) Hebrew answers every address with no language and is in the menu while it is a draft, through `default_may_be_draft` in `data/markets.json`; search still treats it as a draft (noindex, no hreflang, no sitemap) until it is live.
  Built in L5a (2026-11): `data/languages.json` lists en live and the nine others draft. Owner, 2026-11-07: Hebrew is a draft (339 of 1,662 strings translated, no native review) until L5b wave 1 finishes it and a native reviewer signs off, so for now Hebrew leaves the menus, hreflang and sitemap and `/he/` answers `noindex`; an Israeli visitor is offered English. `scripts/check_i18n.py` fails when a live language has an untranslated or fuzzy string or no `reviewed_on` date.
- D4 Waiting-list email. Double opt-in (one confirmation email) inside a daily ceiling for the list (DRAFT 30), so sign-in codes and Mekong keep their share of the 100 emails a day that Resend Free allows. Over the ceiling an entry waits as pending. A separate or paid Resend plan needs the owner's approval of a quoted cost.
- D5 Nonprofits first. Nonprofit sign-up opens before volunteer sign-up, once the legal pack clears (`BV_NONPROFIT_OPEN`). Staff approval stays. Built in L8a and OFF (legal item 55): the nonprofit door of Join then takes any address while volunteers and businesses stay by invitation; to open it set the repository variable `NONPROFIT_OPEN` to 1 and run the deploy (`apps/orgs/NOTES.md`, "L8a switch").
- D6 Unclaimed pages stay `noindex` (decision of 2026-10-27 stands). Directories and search on our own site are the way in; claim invitations (G1b) are the way up.
- D7 First volunteer release. The owner names one city per country (`docs/VISION.md` section 15, item 5, still open). Recommended: where the owner can meet nonprofits and businesses in person; the waiting list's city answers confirm demand.
- D8 Levels and rewards. L6a simplifies the words only. The ladder (alphabetical fruit order, the hours curve) stays as the founder set it until the owner decides; recommended to decide before the first business meeting.
- D9 Order against the profile-photo work (E1b, AV1). Launch readiness first; E1b and AV1 follow M1.

## "All volunteer organisations, in their versions of the site"
- Already loaded (2026-11-03): US 1,255,081 Publication 78 public charities plus 222,597 EO BMF entries; Israel the amutot register, 3,197 endowments and 2,000 public-benefit companies. Each has an unclaimed page and is found by search only.
- Gaps: no way to browse; nothing says how many are listed; most are not volunteer-taking organisations, so the useful layer is the claimed ones that post days. L7 adds browsing and real counts; L8a and the claim invitations move organisations from the first layer to the second.
- Not available: a list of named people (the Ministry of Welfare coordinators list is refused in `docs/RESEARCH.md`). Any new open list needs a licence line and a legal item first (L7).

## Owner actions (one small step each when the time comes)
1. Name the first city in each country (D7).
2. Give the domain a mailbox that someone reads (the .org has no MX record today) and choose the contact address.
3. Add the DMARC record (the exact record is in the `bv-security` pull request).
4. Decide whether Better Volunteer gets its own Resend account (D4) before invitations go out in batches.
5. Send the legal pack to Omer Hanegbi or Omri Siri: privacy notice, terms of use, the 18+ rule, waiting-list consent and retention, accessibility statement, entity type (item 13), trademark (item 1), the hero photo licence (item 9); the new items 39 to 42 in `docs/PLAN.md`.
6. Supply the About page content: names, roles, photographs with consent, entity name.
7. Name a native reviewer per language: Hebrew first, then Russian and Arabic, then Spanish and Chinese.
8. Choose the first 20 nonprofits per city to approach, and the first 10 businesses.
9. Go-live session: scheduled jobs (pending waiting-list confirmations, H5 register refresh, S2 reminders), a quote for a warm Cloud Run instance, and the load balancer with rate limits before the public launch.

## How the slices run
- One Sonnet session per slice, on `feat/<slice>`, stacked in this order because they share lines (`INSTALLED_APPS`, `config/urls.py`, the base template): L2, L1, L3, L4, L5a, L6a, L5b wave 1, L7, L8a, L8b, L6b, L9, L5b waves 2 to 4. Prove independence with `git merge-tree` before running two at once.
- Each slice: `scripts/check.py`, the full tests, `scripts/shot.py` at 375 and 1280 px in he and en (right-to-left checked by eye), and `scripts/budget.py`; values recorded in the pull request. The owner merges after `guards` and `image` pass; read the `main` runs afterwards.
- L2's `deploy.yml` and `docs/OPS.md` hunks belong to the go-live track (`docs/SPRINT.md`, Boundaries): review them as such.

## Measures (DRAFT; weekly from the first day of the waiting list)
- Waiting list: entries by door, country, language and city; share confirmed; share invited and joined.
- Supply: claimed nonprofits, upcoming days, median hours to decide a claim.
- Demand: first verified hour within 14 days of joining; pledged businesses per city. `docs/VISION.md` section 14 targets stand.
- Guards: LCP under 2.0 s on 4G (1.2 s measured 2026-11-04; the landing page on slow 4G was 2.9 s), CLS under 0.05, page JavaScript under 30 KB.

Not verified by this plan: market sizes, the licences of any new open list, the price of a warm Cloud Run instance, the ranking of US languages. Each slice records what it measures.
