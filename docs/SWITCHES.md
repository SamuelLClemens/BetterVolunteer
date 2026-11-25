# Switches: built, on, and held

Status on 2026-11-16. The owner decided the switches on 2026-11-14. Pull requests 150 to 156 are merged. Pull request 153 (background checks and the nonprofit contact and banner) merged on 2026-11-16 as merge commit 03ef06b; pull request 154 (the record of the switches) as b31c80c; pull request 155 (MS1 messaging safety, no switch) as 60d4fb2; and pull request 156 (NP2 part 2, with its three new switches OFF) as ec27c32. No live page shows the switches of pull request 153 yet. The owner decides every switch. A build session changes a switch only on the owner's instruction.

## How to switch an item on

1. Tell a build session the item name in the first column, for example "switch on background checks".
2. The session makes one pull request that changes only the values listed, records the owner's decision under the legal item in `docs/PLAN.md`, and runs the checks.
3. The owner merges the pull request. The session then verifies the live site after the next deploy (once a day at 04:23 UTC, or by hand: `docs/OPS.md`).

## On

| Item | Switch | Legal items | Status |
| --- | --- | --- | --- |
| Visit counter | `data/analytics.json` `enabled` | 43 | On. The processor question is open. |
| Saved searches and digest | `data/find.json` `saved.enabled` | 116 | On. |
| Nearby search | `data/nearme.json` `enabled` | none | On. Uses a typed place only, never a browser position. |
| Messages | `data/messaging.json` `enabled` | none | On. The safety queue (MS1) is merged in pull request 155 and adds no switch. |
| National Park Service events feed | `data/external_feeds.json` `nps_enabled` | none | On. Its terms and attribution are not yet checked. |
| Other opportunities: platform links | `data/external-links.json` `enabled` | 60 | On, merged in pull request 151. |
| Other opportunities: national days | `data/national-days.json` `enabled` | 59 | On, merged in pull request 151. |
| Calendar feeds | `data/external_feeds.json` `enabled` | 45 to 50 | On, merged in pull request 152. Tried on 2026-11-16 against two public Google calendars (US and Jewish holidays); a nonprofit's own calendar is not yet tested. |
| Private volunteer notes | `data/volunteers.json` `notes_enabled` | 129 | On, merged in pull request 152. |
| Background checks and police certificates | `data/skills.json` `checks_enabled` | 105, 106 | On, merged in pull request 153. Both options, as the switch is built. No live page shows it yet: no volunteer day is open. |
| Nonprofit contact and banner | `data/org_profile.json` `enabled` | 66 | On, merged in pull request 153. Publishes contact details and images. No live page shows it yet: no nonprofit page is claimed. |
| Job openings | `data/jobs.json` `enabled` | 80 to 84 | On, merged in pull request 150 and deployed on 2026-11-14. |
| Quests, cause passport, monthly rhythm, level-up moment (GM1) | `data/quests.json` `enabled` | 143, 146 | On since pull request 162 merged (the owner's decision of 2026-11-17, ahead of counsel's answer on items 143 and 146). Private pages for the signed-in member (`/quests/`, `/passport/`, `/level-up/`) and a card on the member home; nothing public and no ranking; only verified hours move any of it. Defaults built: the causes a member follows are stored privately, the rhythm is shown to the member only. Rollback: false in a pull request. |
| Teen and family filters | `data/find.json` `good_for.families` and `good_for.teens` | 115 | On (the owner's decision of 2026-11-17, ahead of counsel's answer). Minors are involved. Rollback: false in a pull request. |
| Hours report | `BV_HOURS_REPORT` (environment, defaults to on) | 13 | On (the owner's decision of 2026-11-17, ahead of counsel's answer). A nonprofit's team downloads volunteers' display names with their hours. Rollback: `BV_HOURS_REPORT=0` or the default in a pull request. |
| Staff measures page (ME1) | `data/measures.json` `enabled` | none; owner items 138 to 142 (`docs/PLAN.md`) | On (the owner's decision of 2026-11-17, definitions as built). Staff only: everyone else gets a 404. Shows the section 13 measures per launch metro, each with its DRAFT target, from rows already stored; nothing is sent or stored. Rollback: false in a pull request. |
| Guide character (TR2) | `data/mascot.json` `enabled` | 20, 88 | On since TR2 (the owner's decision of 2026-11-24 on item 88, ahead of counsel's answer on items 20 and 88). The logo figure, named Better Volunteer, shows on the 404 page, the welcome card, the level-up moment and two empty states. Rollback: false in a pull request, or replace the folder `static/brand/mascot/` and the data file (no template change). |

## Built and held

| Item | Switch | Legal items | What holds it |
| --- | --- | --- | --- |
| Sponsor slots | `data/revenue.json` `ads_enabled` | 67, 71 to 73 | Money. No sponsor and no price yet. |
| Ad-free membership | `data/revenue.json` `adfree_enabled` | 68, 70 | Money. No price and no payment provider set. |
| Nonprofit invitations | `data/supply.json` `enabled` | 125 to 128 | Sends email to nonprofits. |
| Registry lists (four) | `data/registry_lists.json`, each `lists.<name>.enabled` | 51 to 54 | Each list needs its licence line in `docs/RESEARCH.md` section 7 first. |
| Old Israeli address redirects | `data/countrysplit.json` `redirects_enabled` | 101 | The Israeli data must move first (`docs/OPS.md`, Country split). |
| Privacy notice, terms, accessibility statement | `data/legal.json` `enabled` | 42 | Counsel's name and approval date must be recorded in the data. The code refuses without them. |
| About and Contact | `data/about.json` `about.enabled` and `contact.enabled` | 42 | The owner's content is missing: a mission, a named person and an address. |
| Nonprofit sign-up before volunteers | `NONPROFIT_OPEN` (repository variable) | 55 | The owner decided ON on 2026-11-17, ahead of counsel's answer. Not switched yet: set the variable (`IL_NONPROFIT_OPEN` for Israel, to be confirmed) and run the deploy workflow after the deploy of the pull request that records this. |
| Sign-up for everyone | `BV_INVITE_ONLY=0` (environment) | none | Invitation-only stays on. MS1 is merged in pull request 155; the owner has not decided to open sign-up. |
| Widget, badge and share links (NP2 part 2) | `data/volunteers.json` `embed_enabled` | 135 | OFF. Lets other sites frame the nonprofit's card and badge, and shows its team the codes and share links. |
| Demand insight (NP2 part 2) | `data/volunteers.json` `demand_enabled` | 136 | OFF. Counts of members near a nonprofit; no count under 10 people (DRAFT floor `demand_min_people`). |
| Structured data for paid job openings (NP2 part 2) | `data/jobs.json` `structured_data` | 137 | OFF. Publishes a live opening as schema.org JobPosting data. Volunteer days carry Event data instead, with no switch. |
| Quests for members under 18 (GM1) | `data/quests.json` `minors_enabled` | 86, 145 | OFF. Nobody under 18 can join yet; `apps/quests/minors.py` is where an age band (SO1) plugs in. |
| Share card and links of the level-up page (GM1) | `data/quests.json` `share_enabled` | 144 | OFF. One sentence, a WhatsApp link, an email link and the address of the public levels page; no name and no hours; never for a member under 18. |
| Benefit engine: offers, allocation and ledger (G4a, G5) and its pages (G4) | `data/benefits.json` `enabled` | 14, 154 to 158 | OFF. The pages (G4) are the offers wall `/rewards/offers/`, Claim, the For you section on Rewards and, on a business's Offers page, Your offers, List an offer and Withdraw; each answers 404 while OFF, and only a unit a member already claimed still shows on Rewards. Businesses list offers and staff (superusers) approve them; each day an offer releases its units divided by its days left; free units are held 72 hours for members in a fixed order and never given twice; the ledger replays to the balances. Gift cards also need `cash_yearly_cap` (empty: none). Before ON: schedule `manage.py allocate_benefits` once a day; D3, so a cashier can record the use of a claimed unit (without it every claimed unit goes back to the business unused); read the Donate card's sentence that appears while ON ("Offers are open: see For you below. Donating a benefit does not work yet.") with the Donate text of G6. ON in the sandbox. |
| Donate and the Community Pool, referral nominations (G6) | `data/benefits.json` `pool_enabled` | 159 to 162 | OFF. Needs `enabled` too. A member can Donate a unit held for them (the wall's sheet and For you); the daily run donates a unit for a member whose saved Donate choice says so; donated units are held first for members a referral partner nominated and who accepted (183 days, `nomination_days`), then in the usual order. Superusers make a nonprofit a referral partner at `/en/admin/benefits/referralpartner/`; its owners and admins nominate by email address from a link on the volunteer list. Every page answers 404 while OFF; while OFF a unit already in the pool still goes back to its business at the offer's end. Before ON: items 159 to 162, and `allocate_benefits` in the daily jobs (it runs the pool step as well). |
| Business logo and banner (BZ1) | `data/business_page.json` `images_enabled` | 163 | OFF. The owner or an admin of an approved business uploads a logo and a banner, ticking that the team may show them; they show on its page, in the directory, on its chip on the offers wall and on the sticker. Anyone signed in may report a picture, staff may hide it, removing it deletes the file. Before ON: item 163. ON in the sandbox. |
| Business public contact (BZ1) | `data/business_page.json` `contact_enabled` | 164 | OFF. The business's public email and phone show to everyone on its page. The two fields on the page settings appear only while this is on (the nonprofit switch of item 66 no longer opens them for a business). Before ON: item 164. |
| Directory of businesses that give back (BZ1) | `data/business_page.json` `directory_enabled` | 165 | OFF. `/give-back/` lists, for one country, the approved businesses whose pledge is live, grouped by launch metro; Perks near me links to it and the sitemap lists it while on. Before ON: item 165 (and decide whether to add a menu item: today only a link on Perks near me and on each business page leads there). |
| Badge tiers (BZ1) | `data/business_page.json` `tiers_enabled` | 166 | OFF. Supporter, Partner and Champion from the DRAFT numbers in the `tiers` rules of the same file (3 months and 10 members; 12 months, 30 members and an approved offer); only the word shows, never a count. Before ON: item 166, and the owner sets the numbers. |
| Window sticker (BZ1) | `data/business_page.json` `sticker_enabled` | 167 | OFF. A printable page with the Better Volunteer name and figure, the business's name, the discount and a QR code of its page. Before ON: item 167. |
| Growth numbers for a business's team (BZ3) | `data/business_page.json` `growth_enabled` (and `growth_window_days`, DRAFT 90) | 168, 173 | OFF. The team of an approved business reads on its page, and as a CSV at `/o/<org>/manage/growth.csv`, its new and returning volunteer-customers, a repeat rate, visits, the perk cost and the cost for each visit, and the ledger's units released, held, claimed, used, donated and returned with the members reached. Counted from card scans and the ledger, never a name; every figure that rests on fewer than 10 people reads "Fewer than 10" (the floor is fixed in `apps/measures/rules.py`, no data file lowers it). The dashboard links to it. Before ON: item 168. ON in the sandbox (Sunrise Cafe has made-up scans). |
| Sponsored volunteer days (BZ3) | `data/revenue.json` `sponsored_days_enabled` | 169, 171 | OFF. Staff record a business as sponsor of one day in the admin (`/en/admin/sponsors/sponsoreditem/`; no price is stored or shown); the day's card and page and the business's page then show "Sponsored" and "by <business>". It needs `ads_enabled` too (item 171; only the sandbox waives that), shows only inside its dates, only after staff tick that the nonprofit agreed, and never to a signed-in minor or an ad-free member. Before ON: item 169, and the nonprofit's agreement for each day. ON in the sandbox. |
| Sponsored quests (BZ3) | `data/revenue.json` `sponsored_quests_enabled` | 170, 171 | OFF. The same for a quest of `data/quests.json`: its card and the business's page show the sponsor under the word Sponsored. Before ON: item 170. ON in the sandbox. |

## Not built yet

- G4a, G5 and G4 are built OFF (`apps/benefits`: the backend, the offers wall, For you and the business's offer form). G6 (Donate and the Community Pool) is built OFF behind `pool_enabled`. Not built from them: a scan code for vouchers at the counter (D3) and a page for the benefits-safe setting. The business report (G9) is the growth numbers of BZ3.
- BZ1 is built OFF behind five switches (the rows above). Not built from it: sponsored goals and a company's volunteering on the business page (GM2, BZ2), a map on the directory (Perks near me has one), and a menu item for the directory.
- NP2 part 2 is merged in pull request 156 with its switches OFF. Not built yet: generated share images (share cards are links and a card preview; an image needs a dependency the lock file does not have).
- GM1 is built in pull request 162. Not built from it: crew quests (SO1), the celebrating character (TR2), signed badges (PS1), a generated share image and an Explorer badge on the public profile.
- BZ3 is built OFF behind three switches (the rows above): growth numbers, sponsored days and sponsored quests. Not built from it: sponsored community goals (the goal is GM2's; it reads `apps/sponsors/sponsored.py`), a business buying offers into the Community Pool (G8's second half, item 172), the "verified hours thanked" figure of G9 (it needs the hours table; BZ3 reads only the ledger and the card scans), and a print button on the growth section (the browser's print works).
- GM2, SO1, SO2, SO3, BZ2, NP3, TR3 and PS1, in the order of `docs/MASTER-PLAN.md` section 14.
- CS3b: `BV_COUNTRY=US` on the United States deploy, after the Israeli data move.

## Status and open decisions on 2026-11-16

Verified on 2026-11-16:

- Pull request 153 merged as merge commit `03ef06b`. Its head, `c3d9648`, is an ancestor of `origin/main`, and its branch holds no later commits.
- The checks on the head passed before the merge: `guards` and `image`. On the merge commit, `image` passed at 20:39 UTC and `guards` at 20:44 UTC.
- Smoke tests before the deploy of `03ef06b`: 8 of 8 on https://bettervolunteer.org, and 9 of 9 on https://il.bettervolunteer.org with `--country IL`.
- The deploy of `03ef06b` completed with success for the United States and Israel at 20:48:01 UTC. Smoke tests after that deploy: 8 of 8 on https://bettervolunteer.org, and 9 of 9 on https://il.bettervolunteer.org with `--country IL`.
- Pull request 154 merged as `b31c80c`. Its `guards` and `image` passed on the head `75447c3`. Its deploy completed with success, and the smoke tests after it passed at about 21:16 UTC: 8 of 8 on https://bettervolunteer.org, and 9 of 9 on https://il.bettervolunteer.org with `--country IL`.
- Pull request 155 (MS1) merged as `60d4fb2` at 21:12:55 UTC. Its `guards` and `image` passed on the head `75e060d`. Its added lines name no switch, and no switch file changed. It adds migration `0004_ms1_safety`.
- Pull request 156 (NP2 part 2) merged as `ec27c32` at 21:15:32 UTC. Its `image` check passed on the head `e901c00`, and its `guards` check was pending when read. Its three new switches are OFF: `embed_enabled` and `demand_enabled` in `data/volunteers.json`, and `structured_data` in `data/jobs.json`.
- Calendar feed test on 2026-11-16: the app's own fetch, decode and parse code ran against two public Google calendars, and nothing was stored. The US holiday feed gave 16 days in the 180-day horizon, from 120,685 bytes and 317 event lines, in 0.84 s. The Jewish holiday feed gave 76 days, from 522,474 bytes and 1,267 event lines, in 0.86 s. Nothing was dropped or truncated. Four inputs were refused as designed: a plain http address, an address literal (127.0.0.1), a private address literal (10.0.0.1), and a page that is not a calendar.

Not verified yet:

- No live page shows either switch of pull request 153. The opportunities page reads "No volunteer days are open yet", and the public nonprofit list links to no claimed page.
- Calendar feeds have not been tried against a nonprofit's own calendar, and the feed job has not been checked on the live site. The private notes need a nonprofit team sign-in.
- The deploys for `60d4fb2` (pull request 155) and `ec27c32` (pull request 156) were not listed at 21:16 UTC, and the guards run for `ec27c32` was still running. Their smoke tests have not run. The `guards` check of pull request 156 was pending when read, so its result on main is not yet recorded.

Open decisions for the owner, with the recommended option for each:

- Counsel's written answers on items 105, 106 and 66. Both switches are on, and no written answer is on file. Recommended: request them now.
- The next slice after pull requests 155 and 156. Recommended: the first unbuilt slice in `docs/MASTER-PLAN.md` section 14 that needs no legal answer.
- The held switches in the tables above. Recommended: keep each one held until its prerequisite is met.
- The Israeli data move in `docs/OPS.md` (Country split). Recommended: run it before CS3b sets `BV_COUNTRY=US`, and announce nothing for Israel until item 44 is answered.
- Decided on 2026-11-16: the build prompt in `docs/HANDOFF.md` again refers to the merge rule in Build track, the owner's recorded Phase 0 rule. It allows a session to merge once `guards` and `image` are green on its head and no gated part is switched on.
- Decided on 2026-11-16: the calendar feed test uses public calendars, as the owner chose. A nonprofit's own calendar is still untested.
