# Better Volunteer — master plan (owner's requests of 2026-11-13 and 2026-11-24)

Status: plan, not built. A build session reads section 14 (slice rows) and the one section its slice names, never this
whole file. Section 2 holds the owner's decisions; every number marked DRAFT is a starting value the owner confirms.
Legal questions are items 85 to 94 in `docs/PLAN.md`, for Omer Hanegbi or Omri Siri.

Position: no other service combines every registered nonprofit pre-listed, verified hours that earn local perks, a
social life built on shared volunteer days, and a separate, locally tuned site per country.

## 1. The owner's request (verbatim, 2026-11-13)
> 134 merged. smoke test all merged and unsmoke tested and do anyything else needed post merge on the ones merged and then lets move forward and understand that in the search we need to make a filter for location, interest area to start and then in the future when the org start to populate the data point the skills needed by the org from volunteers.
> Volunteer orgs should be able to add volunteer opportunities and skills need should be part of that too.
> The calendar needs to be populated and the filter needs to be able to help the user find what they need.
> Israel and USA need to be very separate and in the end might actually be a separate site so lets build with that in mind and also fix any previous builds to accomdate that. It would be great if there could be one Better Volunteer . Org site and then a list of countries where Better Volunteer has been adapted and idealy it would be international in all countries that are in the world community. To start I want to really build out the USA and Israel parts of it and want to keep it separate. In the future the hope is that when there are millions of users internationally that a user in the usa could go to israel and get the discounts because they are a better volunteer, but that is way down the road.
> For now in the build we want to focus on making the usa and israel a perfect place for volunteers to find volunteer opportunities, connect with other people that they volunteered with and a way to really build out a social life that is centered around volunteering to promote more volunteering in the world.
> We need to make all the aspects and features fun and gamify the entire process
> I want a full plan for making this site the site that people use when they want to find volunteer opportunties, find volunteer jobs, explore nonprofits, see autrusitic business, connect with people who volunteer.
> nonprofits, should be able to find more volunteers and more skills that they are looking for and make their work more accessable and visable to the people they want it to be there for
> companies can show they care about their communities and also get markeeting and also get customer acquisition and retention from this program
> each track, volunteers, nonprofits and companies should all have a different color theme like they do at the start of the site to differentiate the different tracks and to add color
>
> The logo character should be used in a fun way and maybe a video of that character explain how the site works should be on the about page of the site
>
> The site wants to make the process fun and maximize user experenience to make for the best and only tool in the space that offers what Better Volunteer offers
>
> You are the experts, from physcologists, to gamers, to volunteer coordinators, to all the other professions of people who hold the right skill sets to inform the  building of the site should be in the room and part of the process and

## 2. Decisions (owner, 2026-11-13)
1. Addresses: the United States stays at bettervolunteer.org; Israel moves to il.bettervolunteer.org. Each site has a
   Countries page that lists the other countries and a "Bring Better Volunteer to your country" sign-up.
2. Separation: one codebase, one deploy per country, each with its own Cloud Run service, database, image bucket,
   secrets, backups and daily jobs. This replaces "one site with a strict country switch" (2026-11-10): a list cannot
   mix countries because the other country's rows are not in its database.
3. Accounts: one account per country. Later the Passport (8.9) carries level, hours and badges across borders without
   a shared database.
4. Launch focus: one metro area per country first. SU1 proposes each metro from data (claimed nonprofits, waiting-list
   sign-ups, enriched pages); the owner confirms.

## 3. Where we stand (measured 2026-11-13)
- Live (main `d4adea1`, `guards` and `deploy` green, smoke 8/8): claimable and enriched nonprofit pages from the US and
  Israeli registers (unclaimed pages with real content are indexed), claims with staff review, volunteer days with
  weekly or monthly repeats, Calendar with filters (cause, place, need, length, time of day), Near me (`/near-me/`,
  cause and distance, no menu link), messaging with silent block, 20 fruit levels with Active membership, the base 5%
  card, business pledge, Perks near me and Scan, people you met with WhatsApp or text invites, the contributions
  profile and thermometer, reviews and endorsements, Log hours with location evidence, QR check-in, reminders and day
  messages, the waiting list with invitations (invite-only), English live and nine draft languages.
- Supply: the live `/en/calendar/` page shows 51 "Listed from" entries from the National Park Service import (the
  trial found 172 US days in 23 parks). Israel has no free source and 0 listed days. Days posted by nonprofits: 0 in
  both countries at the last count (2026-11-10).
- Built and OFF: job openings (J1), the hours report, About, Terms, Accessibility, Contact and Privacy pages, the
  other-opportunities page and national days, nonprofits' own calendar feeds (R1b), sponsor slots and ad-free
  membership with a payment adapter (`ads_enabled` and `adfree_enabled` false), NP1 profile extras, the open nonprofit
  door, the extra register lists.
- Defect (X1): the National Park Service key never reaches `bv-refresh-feeds`. The deploy adds it only when
  `gcloud secrets describe bv-nps-api-key` succeeds; `bv-deployer` holds only `roles/run.developer` and the secret
  grants only `bv-runtime`, so the check fails silently and the job runs on the public demo key.
- Not built: per-country instances, the Countries page, skills on opportunities, one Find page, saved searches,
  crews, quests, the cause passport, recaps and kudos, track colour themes, the character companion and explainer,
  company volunteering, the business directory, the benefit engine (G4 to G6), the installable app (F1).

## 4. Principles (every slice)
- Nobody ever loses anything they entered: additive migrations, copy before move, purge only after verification and a
  backup.
- Countries are separate by construction, not by filter.
- Only verified actions earn progress or perks; nothing rewards a click, a sign-up without attendance or a review.
- Private by default; every social surface is opt-in; minors always get the safest mode.
- Accessible and right-to-left first: WCAG 2.2 AA, Israeli Standard 5568, designed at 375 px first.
- Free first: no paid service without an owner budget; self-host what a page needs.
- Every gated part ships behind a named switch, and the slice records its state.
- No dark patterns: no fake scarcity, no shame, no loss-framed nagging, no endless feed.

## 5. The room (each seat's calls)
- Motivation psychologist: build on autonomy, competence and relatedness. Perks thank people; they must never feel
  like pay, or they crowd out the reason people came (the overjustification effect). The first day and the second
  sign-up decide retention, so design them as carefully as the home page. Every sign-up offers "Add to calendar" and a
  reminder, because a concrete when-and-where plan raises follow-through.
- Game designer: one core loop (find, commit, show up, reflect, grow) and every feature feeds it. Quests start with
  step one already done; a cause passport rewards variety; a monthly rhythm replaces daily streaks; collective goals
  replace individual leaderboards. Celebrate at the peak (check-out) and at the end (the recap).
- Volunteer coordinator: no-shows are the coordinator's largest cost: confirm 48 hours before, offer one-tap "I cannot
  come" that releases the spot to a waiting list, and keep reliability visible to the coordinator only. Roles with
  clear tasks, skills and requirements fill faster than "help needed". Group slots and repeating roles fill calendars.
- Nonprofit director: posting must take under three minutes from a template or a paste. Show us people with the
  skills we lack, give us exportable hours and impact numbers for funders, and make our page the one the public finds.
- Community and trust lead: social life grows from shared verified days: people you met, crews, recaps. Day chat is
  for confirmed attendees and only around the day. Report and silent block everywhere; no messages between an adult
  and a minor; photos of faces only with consent; no photos of beneficiaries by default.
- Product designer: one Find page with one filter bar replaces three entry points. Each track keeps its colour on
  every page. Every empty state leads somewhere useful. Everything works without JavaScript and right to left.
- Brand and animation director: the character is the guide, not decoration: it welcomes, explains, celebrates and
  fills empty states. Animate in SVG with captions as real translatable text, not one video file per language.
- Search and data engineer: PostgreSQL full-text and trigram search, coarse places from `data/places.json`, counts per
  filter value and the filters in the URL. No PostGIS and no third-party map tiles until density justifies them
  (third-party tiles failed silently on another project). A skills filter appears only when a metro has enough
  opportunities that name skills.
- Growth and partnerships lead: density beats breadth, so one metro per country. Loops: bring a buddy, crew invites,
  the nonprofit widget and "Volunteer with us" badge, share cards, school service-hour certificates, company teams.
  Structured data: Event on days, JobPosting with `employmentType` VOLUNTEER on roles and jobs.
- CSR and local-marketing lead: businesses join for measurable outcomes: new customers, repeat visits, employee
  engagement and a credible local story. Give them a directory listing, a badge, a window sticker, sponsored community
  goals and a report that hides any cell under 10 people.
- Localization lead: Israel and the United States differ beyond language. Israel: a Sunday-to-Thursday week, Shabbat
  and holidays, kilometres, shekels, WhatsApp first, high-school social-involvement hours. United States: several time
  zones, miles, dollars, school and honour-society service hours, national days of service.
- Platform engineer: one image, one deploy per country through a country matrix, separate backups and jobs, a smoke
  test per host, and the load balancer before the public launch.
- Legal seat: Omer Hanegbi and Omri Siri. Builders send questions (items 85 to 94); they do not answer them.

## 6. Countries: one codebase, one instance per country (lane 1)
6.1 Runtime (CS1). `BV_COUNTRY=US|IL` makes a deploy an instance of that country: `markets.of(request)` returns it,
the market cookie and switch are ignored, every country filter stays as defence in depth, and an object of another
country answers 404. Unset keeps today's two-market behaviour, so CS1 ships without changing the live site.

6.2 Per-country data (CS1, CS4). `data/countries/<cc>/<file>.json` overrides `data/<file>.json`: languages offered,
national days, external links, launch numbers, business floors, legal texts, places, register lists, units (miles or
kilometres), week start and weekend days, holidays (a yearly static file, self-hosted), crisis lines, currency (USD or
ILS) and time zones (each US day shows in its own local zone; CS4 verifies this).

6.3 Infrastructure (CS2). Israel gets `bv-web-il`, its own Neon project, `bv-il-*` secrets, bucket `bv-images-il-4817`,
`bv-il-*` jobs and its own backup. The deploy builds once, then runs backup, migrate, deploy and smoke per country;
`daily-jobs.yml` loops over countries. Owner steps, one per message: the Neon project, the `il` record in Cloudflare,
approval of any cost.

6.4 Hosts and identity. Cookies stay host-only, so sessions never cross; CSRF trusted origins are set per host; both
instances use the passkey relying-party ID `bettervolunteer.org`, so passkeys made before the move keep working (CS2
proves it with a test account). One sending domain; the sender name names the country. The Resend free plan's caps
are shared with Mekong: measure them before invitations open.

6.5 The split (CS3).
1. Back up both databases.
2. Copy every Israeli row and its dependants to the Israeli database in dependency order with a management command,
   and copy their images to the Israeli bucket.
3. Verify per table: row counts, key checksums, verified hours per member.
4. Point `il.bettervolunteer.org` at the Israeli instance and add 301 redirects from the root for Israeli paths
   (nonprofits, days, profiles).
5. Keep the Israeli rows in the US database, hidden by instance mode, for 30 days (DRAFT), then purge them with a
   backup kept (retention: item 85). A member active in both countries gets an account on each, each with its own
   history; a dry run counts them first.

6.6 Front door (CS4). The market switch becomes a Countries link: `/countries/` lists the United States and Israel
(with עדיף להתנדב) and a "Bring Better Volunteer to your country" sign-up; robots, sitemaps, canonical and hreflang are
per host; analytics hosts are per country.

6.7 Load balancer (go-live track, before the public launch). A global external Application Load Balancer with
serverless NEGs and host rules for both instances and Google-managed certificates; `ALLAUTH_TRUSTED_PROXY_COUNT` rises
by one in the same pull request.

## 7. Volunteers: find, show up, belong (lane 2)
7.1 One Find page (FD1). `/find/` with tabs Opportunities, Nonprofits, Perks (and Jobs once J1 is on); Calendar and
Near me become views of it and their old addresses redirect. Filters live in the URL and work without JavaScript:
- Where: near me (browser position after a tap, never stored), city or ZIP, online; radius in miles (US) or
  kilometres (Israel).
- Interest: causes, several at once.
- When: dates, weekday or weekend, time of day; in Israel also "not on Shabbat or holidays".
- Commitment: one-off, repeating, ongoing role, length.
- Good for: groups, families with children, teens, wheelchair access.
- Skills: shown once 20% (DRAFT) of a metro's upcoming opportunities name a skill.
- Language spoken at the opportunity.

Each filter value shows its count. Zero results offer a wider radius, the nearest options, online roles and "Tell me
when one appears" (a saved search with a capped digest). Each card says why it shows (near you, your cause, your
skill, people you know are going). Budget: 300 ms server time at 10,000 upcoming opportunities (DRAFT, synthetic data).

7.2 Opportunities with roles and skills (OP1). An opportunity (dated, repeating or ongoing) holds roles. Each role has
spots, skills (required or nice to have, from `data/skills.json`, DRAFT, about 40 skills in 8 groups, the same keys as
the endorsement skills in `data/ratings.json`), minimum age, requirements (training; a background check in the US or
a police certificate in Israel, shown as the nonprofit's requirement and never stored by us), physical demands,
accessibility, languages, what to bring, group size and sign-up mode (instant or approval). Posting offers ten cause
templates, duplicate, repeat and paste-to-draft (a deterministic parser now; an AI drafter only with a budget). The
exact address of a private site shows only to confirmed volunteers. A member's profile lists skills three ways:
declared, endorsed (C8) and used (verified days with that skill). A new skilled role notifies opted-in members with
that skill nearby, within a daily cap.

7.3 Showing up. "Add to calendar" on every sign-up, the reminder the day before (live), a confirmation 48 hours before,
one-tap "I cannot come" that offers the spot to the waiting list, QR or card check-in (live).

7.4 Belonging (SO1, SO2, SO3).
- Crews: 2 to 12 people (friends, family, coworkers, classmates), invited by link; a crew sign-up holds spots for 24
  hours; the crew page is private by default; crew level grows from shared verified hours.
- Bring a buddy: share one day with one held spot over WhatsApp, text or email.
- Recap after check-out: the nonprofit's outcome numbers ("you and 14 others packed 600 meals"), photos with consent,
  one-tap kudos from a fixed positive list, people you met (live), the next suggestion and a share card.
- Day chat: confirmed attendees only, open 48 hours before, read-only 72 hours after, report and block, never between
  an adult and a minor.
- Follow nonprofits; see which connections are going (each person opts in).
- After-good socials: a partner business hosts a get-together after a day, with a perk; the recap invites the crew.

## 8. The game (GM1, GM2, PS1)
8.1 Core loop: find, commit, show up, reflect, grow, find again. Every mechanic below feeds one step.
8.2 What exists: 20 fruit levels from current verified hours, Active (8 verified hours in 365 days), badges in tiers,
the thermometer. GM1 adds the level-up moment: the character celebrates, a share card, the perk now unlocked.
8.3 Quests (`data/quests.json`, DRAFT): the first-steps quest (five steps with the first already done: profile,
causes, a saved search, a first sign-up, a first check-in); seasonal quests from each country's calendar (Good Deeds
Day and holiday food drives in Israel; Martin Luther King Jr. Day, 9/11 Day and GivingTuesday in the US); skill quests;
crew quests.
8.4 Cause passport: one stamp per cause from verified days; Explorer at five causes.
8.5 Rhythm, not streaks: "N months in a row" with one pause month a year; nothing daily or weekly punishes a missed
week.
8.6 Collective goals (GM2): a metro's monthly hours thermometer, optionally sponsored by a business (labelled);
friendly crew and company-team challenges, opt-in. No public ranking of individuals, and never of minors.
8.7 Kudos and recognition count on the profile but never buy perks; invites earn a badge only (VISION decision 4).
8.8 Integrity: only verified hours move progress; daily caps; anomaly flags (target under 2% of hours, VISION 14).
8.9 Passport (PS1, later): badges and levels issued as signed Open Badges 3.0 credentials per country, shareable to
LinkedIn and school portfolios; a credential from one country unlocks a visiting-volunteer perk tier in another.

## 9. Nonprofits: more volunteers, the right skills, more visibility (NP2, NP3)
- Volunteer list per nonprofit: who signed up and who came, skills, tags, private notes, private reliability, message
  (live), hours report (switch ON after item 13 or the owner's word), CSV.
- No-show tools (7.3) and an automatic waiting list.
- Demand insight: how many members near them follow their causes or hold the skills they need (counts only, shown
  from 10 people, DRAFT).
- Visibility: the rich page (live), Event and JobPosting structured data, share cards, an embeddable widget and a
  "Volunteer with us on Better Volunteer" badge for their own site (absorbs G10), job openings (J1, ON after items 80
  to 84 or the owner's word).
- Get help (NP3): each page can state the services it offers, who is eligible, languages, accessibility and how to
  reach them; a Get help search per metro by need, anonymous and untracked, with the country's crisis lines (988 in
  the US, ERAN 1201 in Israel; confirm both before launch).
- Company team-day requests arrive as offers the nonprofit accepts or declines.

## 10. Businesses: care, marketing, customers (BZ1, BZ2, BZ3)
- Businesses that give back (BZ1): a directory per metro; a business page with its perks, its 5% pledge (live),
  sponsored goals and its employees' volunteering; badge tiers Supporter, Partner and Champion (DRAFT rules); a
  printable window sticker with a QR code.
- Company volunteering (BZ2, absorbs D5): employees join their company's team by work email domain (opt-in), team
  days with nonprofits, team totals and challenges, volunteer-time-off hours and an impact report; the employer sees
  only what each employee consents to (item 90).
- Growth analytics and sponsorship (BZ3, absorbs G8 and G9, uses the merged S1 switches): redemptions split into new
  and returning volunteer-customers, repeat rate, perk cost against visits, every cell under 10 people hidden;
  sponsored community goals, quests and days, always labelled; pricing is the owner's.
- Never: selling or sharing volunteers' personal data, targeting minors, or advertising inside a recap.

## 11. Brand: track colours, the character and the explainer (TR1, TR2, TR3)
- Track colours (TR1): the three doors on the home page define three track tokens (volunteer, nonprofit, business) in
  `static/css/tokens.css`, light and dark. The context in `apps/core/nav.py` sets `data-track` on every page; the page
  head, primary buttons, active tab, chips and progress bars take the track colour; the contrast tests cover each
  track in both themes. Visitors and members belong to the volunteer track.
- The character (TR2): the logo's flying figure becomes the guide: welcome, onboarding tips, empty states, quest
  giver, level-up celebrations, the 404 page. Eight SVG poses: wave, fly, point, cheer, think, hold a map, hold a heart,
  rest. The red cape stays (brand rule); the track colour shows in the halo behind the figure. Owner decisions: the
  name (suggestions: Vee, after the BV monogram; Captain Better; Amp, after "Amplify"), and whether the globe head turns
  to show the Middle East on the Israeli site (the brand rule names the Americas).
- Rights first: the owner built the character from an image found online (2026-10-30) and decided then to wait for
  legal item 20. TR2 and TR3 start once item 20 is answered or the character is redrawn as original artwork with a
  written assignment of rights (item 88).
- The About explainer (TR3): an animated scene sequence in SVG and CSS, about 70 seconds, captions as real
  translatable text, play and pause, mirrored in Hebrew and Arabic, still frames under reduced motion, inside the page
  budget. The About page itself (L6b) needs its data in `data/about.json` before it is switched on. A voiced video for
  social media comes later, with a budget. Script:
  1. The character flies in and the globe turns to your country. "Hi! I help people find good to do, close to home."
  2. Find: the filter bar fills in with near me, causes and skills. "Tell me what you care about. I find it near you."
  3. Show up: sign up, a reminder, check-in by phone or card. "One tap to join. Check in when you arrive."
  4. Grow: verified hours fill the thermometer, the next fruit, a passport stamp. "Every verified hour counts."
  5. Belong: a crew, a recap, kudos, people you met. "Meet people who care like you do. Bring your friends."
  6. Thanks and three doors: businesses' perks, nonprofits get help, then Volunteer, Nonprofit and Business in their
     track colours. "Where do you start?"

## 12. Filling the calendar (SU1, then every slice)
1. Pick the metro (SU1): counts of claimed nonprofits, waiting-list sign-ups and enriched pages per metro; the owner
   confirms one per country.
2. List the 200 (DRAFT) nonprofits per metro most likely to use volunteers (food, animals, environment, older adults,
   youth and education, health, disaster relief) from the registers and enriched pages.
3. Invite them: extend the claim invitation that M2 already sends once to a public contact address with a demand line
   ("12 members near you follow animal welfare"), within a daily cap. Wording and frequency need item 87: Israel's
   Communications Law (section 30A) is stricter than the US CAN-SPAM Act.
4. Make posting effortless (OP1): templates, paste-to-draft, ongoing roles and repeats; a founder-run 15-minute call in
   which the nonprofit posts its first role itself (no staff entry, the rule of 2026-11-10).
5. Partners: municipal volunteering units in Israel and volunteer centres in the US, connected through their own
   calendar feeds (R1b) where they publish them.
6. Feeds: fix the NPS key (X1); trial R1b with three real calendars, then switch it on; switch on the national days
   (R1a).
7. Ongoing and online roles keep each metro's Find page useful between dated days.
8. Open invitations (`BV_INVITE_ONLY=0`) in a metro once it has 30 upcoming opportunities in the next 30 days from 10
   nonprofits (DRAFT; replaces "5 upcoming days per market").

## 13. Measures (per launch metro; DRAFT targets six months after invitations open)
- North star: verified volunteer hours per month.
- Supply: upcoming opportunities in the next 30 days; nonprofits posting; median time to post (under 3 minutes).
- Find: share of searches that end in a sign-up.
- Show-up rate (target 75%); a second verified day within 60 days of the first (target 40% of first-timers).
- Belonging: share of verified days done with a connection or crew member (target 25%).
- Nonprofits: share of spots filled (target 70%).
- Businesses: monthly redemptions and the repeat-redemption rate.
- The pilot measures of `docs/VISION.md` section 14 stay.

## 14. Slice rows
Order from 2026-11-24 (section 17): nothing opens to the public until everything is built, so the order follows
dependencies, one session at a time. Model: Sonnet builds every row unless the row starts with "Opus"; Haiku runs
translation sweeps; each session names its model first and waits for the owner's choice.
- Stage 0, tools that make every later slice cheaper and testable: CI1, SB1, B6 (stop: the owner picks a look), B7a, TR2.
- Stage 1, the privacy foundation: PV1.
- Stage 2, business tools: BZ1, G4, G5, G6, BZ3, BZ2.
- Stage 3, nonprofit tools: NP3, RT1.
- Stage 4, volunteer life: SO1, SO2, JR1, G11, TL1, IM1, GM2, SO3, PS1, TR3, F1, B7b, DN1, T1.
- Stage 5, launch: SR1 to SR3 (go-live track, any time before), RH1 (the owner's full test round), then section 24.
Merged before this order: OP1, FD1, SU1, TR1, NP2, MS1, ME1, GM1. The countries lane goes on apart (the Israeli data
move, then CS3b). The go-live track owns the workflows, `docs/OPS.md` and production settings: CI1 and the test website
of SB1 use its files, and any two slices that edit `.github/workflows/deploy.yml` or `apps/core/` are stacked. The older
queue in `docs/SPRINT.md` continues after Stage 4 for any slice that no row here absorbs.

| ID | Goal | Absorbs | Done when |
|---|---|---|---|
| X1 | The NPS key reaches `bv-refresh-feeds` | — | after a deploy the job lists `NPS_API_KEY` and its log shows the key in use (never the value) |
| CS1 | Instance mode: `BV_COUNTRY`, per-country data loader, 404 for another country's objects, a guard test over every country-bearing model | — | with `BV_COUNTRY` unset the live site is unchanged; with US or IL set no page, list, sitemap, search or message reaches the other country (a test per model) |
| CS2 | Israeli instance infrastructure and the country matrix in the workflows | — | `il.bettervolunteer.org` serves an empty Israeli instance with smoke 8/8; backups and daily jobs run per country; the US deploy is unchanged |
| CS3 | Data split, image copy, redirects (6.5) | — | per-table counts and checksums match; every Israeli member signs in on `il.` with their history; old Israeli paths answer 301; nothing is deleted |
| CS4 | Countries page, per-country files, units, week, holidays, time zones; market switch removed | L5a switch | `/countries/` on both hosts; a US day shows its local time zone; Israel's Find offers "not on Shabbat or holidays" |
| SR1 | Alerts: an uptime check on `/health` for each live host; alert policies for a 5xx rate and for failed Cloud Run jobs (`bv-backup`, `bv-remind-days`, `bv-notify-openings`, `bv-refresh-feeds`); email to an address the owner names; the price read from Google's page and recorded in `docs/OPS.md` before anything is created | — | a temporary check on a path that answers 404 and a temporary job that exits 1 each send one email within 10 minutes, then both are deleted; `docs/OPS.md` lists every check and policy with its monthly cost |
| SR2 | Backups every 6 hours (inside Neon's restore window) and a timed restore drill on PostgreSQL: a copy restored into an empty Neon database by a Cloud Run job, so personal data never leaves Google Cloud and Neon | — | Cloud Scheduler, not GitHub Actions, starts the backup every 6 hours and the daily jobs move with it (owner, 2026-11-17: a GitHub billing block stopped the backup); the drill's row counts match the copy's manifest; the restore time and the age of the newest copy are recorded in `docs/OPS.md` |
| SR3 | Smoke before traffic: deploy each revision with no traffic under a tag, run `smoke.py` on the tagged address, then move traffic (migrations still run first; the additive rule keeps the serving revision working); the run.app redirect in `apps/core/` must let the tagged address answer | — | a test run whose smoke fails leaves traffic on the serving revision; a passing run moves all traffic in the same workflow; `docs/OPS.md` Rollback is updated |
| OP1 | Roles and skills on opportunities, templates, paste-to-draft, profile skills, skill alerts | C13, C17 | a nonprofit posts a repeating role with two skills in under 3 minutes (scripted walkthrough plus one timed person); a member with that skill gets one alert |
| FD1 | One Find page: filters with counts, saved searches and digests, "why shown" | Calendar and Near me become views | every filter works without JavaScript in English and Hebrew at 375 px; zero results always offer a next step; the 300 ms budget holds on synthetic data |
| SU1 | Metro report, nonprofit list, invitation with a demand line, invitation gate per metro | — | the owner confirms two metros; invitations send within caps; the gate opens only at the DRAFT density |
| TR1 | Track colour themes | — | each URL name maps to one track (a test); contrast passes for all three tracks in both themes |
| NP2 | Volunteer list, reliability, waiting-list auto-fill, demand insight, widget and badge, structured data | G10 | a cancelled spot fills from the waiting list with no coordinator step; the widget renders on another origin |
| MS1 | Messaging safety before invitations widen: a staff queue of reports with "hide this member's sending", and an email notice of new messages within the day's email ceiling | — | staff hide a reported member from the queue and that member's messages reach no one (a test); a member with new messages gets at most one notice email a day (a test); merged before `BV_INVITE_ONLY=0` |
| ME1 | Measures for staff: the north star and the measures of section 13 for each launch metro, computed from rows already stored (no new tracking), each beside its DRAFT target | — | a staff-only page (path added to `docs/SITEMAP.md` first) shows every measure for each launch metro; a measure without the data to compute it says "not measured", never an estimate; no number under 10 is shown (a test) |
| GM1 | Quests, cause passport, monthly rhythm, level-up moment | — | tests prove unverified hours never advance a quest or a stamp; a new member sees step one done |
| SO1 | Crews and bring a buddy | — | a crew of three signs up together with held spots; the hold lapses after 24 hours |
| SO2 | Recaps, kudos, day chat, follows and the calm list (section 20) | E2 (part) | a recap appears within 2 hours of check-out; chat closes on time; a minor never sees an adult's message (a test); the list ends with "You are caught up" |
| BZ1 | Businesses that give back: the business page (its logo as the picture, an editable banner and its contact; owner, 2026-11-18), directory, badge tiers, window sticker | — | a pledged business appears in its metro with its tier and logo |
| SO3 | After-good socials with partner businesses | — | a business hosts a social linked to a day and the recap invites the crew |
| BZ2 | Company volunteering workspace and volunteer grants (a company's pledge per verified employee hour, paid outside the site; item 152) | D5 | an employee joins by work domain, a nonprofit accepts a team day, the report hides cells under 10; a grant pledge shows its total on the nonprofit's report |
| BZ3 | Business analytics and sponsorship | G8, G9 | new and returning redemptions show with cells under 10 hidden; every sponsored item is labelled |
| GM2 | Community goals and seasons | — | a metro thermometer resets monthly and names its sponsor when sponsored |
| NP3 | Get help: services on pages and a search by need | — | the search works signed out, records no analytics and shows the country's crisis lines |
| TR2 | The character as a replaceable kit (section 22); starts now on the owner's decision of 2026-11-24 (item 88) | B1 (part) | replacing the folder and the data file changes every page with no template edit (a test); every pose has alt text; poses mirror right to left and stay still under reduced motion |
| TR3 | About explainer | — | plays in English and Hebrew, captions are translatable, reduced motion shows stills, `scripts/budget.py` passes |
| PS1 | Credentials and the Passport | C11 | an Open Badges 3.0 credential verifies; a credential from one country unlocks the visiting tier in the other (test instances) |
| CI1 | Trim GitHub minutes (section 23): reopen the prepared `ci/cut-minutes` change rebased on `main`, then one deploy a day at a fixed hour when `main` changed, plus a manual run; merges stop deploying (the go-live track's files) | — | a docs-only pull request runs no test job; a merge to `main` starts no deploy; the daily run deploys only when `main` changed; billed minutes before and after are in `docs/OPS.md` |
| SB1 | The sandbox (section 18): the seed and the seven test people, Sign in as, Outbox, Clock, Reset, every held switch ON; local first, then the private test website | — | each test person signs in with one tap and reaches their home, locally and on the test website; no email leaves the sandbox (a test); every sandbox tool answers 404 in production settings (a test and a live smoke check); the price is in `docs/OPS.md` before anything is created |
| B6 | Three looks (`docs/VISION.md` section 9, A to C), one screen each: the seasoned test person's member home at 375 px in light, on staff-only pages, with screenshots for the owner | B6 of `docs/SPRINT.md` (trimmed) | the owner picks a look or a mix, recorded in section 17 |
| B7a | Design system v3 in the chosen look: tokens, shared parts, the shell (header, a bottom bar of five, sheets) and the member home; every later slice builds its pages in v3 | B7 of `docs/SPRINT.md` (first half) | the style guide shows every part in v3 in light and dark, left to right and right to left, at 375 and 1280 px; contrast passes for all three tracks; `scripts/budget.py` passes |
| PV1 | Opus. Audiences, connections and their lists, the edit pencil and customisation (section 19) | — | a test for each audience and viewer proves who sees each section and item; a minor's item is never Public (a test); the editor works without JavaScript at 375 px |
| G4 | Offer inventory (`docs/VISION.md` sections 4 and 13) and the offers wall: logo chips in a grid, as card issuers show offers; a chip opens a sheet with the issuer, value, terms and expiry, Claim and Donate instead; staff approval before release | — | an offer of 10 units never releases an 11th; an offer outside its dates never shows; the wall shows each business's logo chip at 375 px |
| G5 | Opus. Allocation engine, ledger and the "For you" surfaces (`docs/VISION.md` section 4) | — | as row G5 of `docs/VISION.md` section 13 |
| G6 | Donate and the Community Pool (`docs/VISION.md` sections 4 and 8) | D4 | as row G6 of `docs/VISION.md` section 13 |
| RT1 | Ratings of volunteers and red flags (section 21), switch `volunteer_ratings_enabled` OFF (items 6 and 16) | — | tests prove no employer, business, member or visitor ever sees a rating or a flag; the volunteer sees each one and can reply; an expired flag disappears |
| JR1 | Memories: the journal and photos (section 20) | E2 (part) | a new entry is Only me (a test); sharing follows PV1; a shared photo carries no location data; a "No photos" day refuses photos tied to it |
| G11 | The professional side of the profile and the record link (section 21; `docs/VISION.md` sections 8 and 13) | — | an expired link shows nothing; a hidden recommendation never appears; each part follows its audience (PV1) |
| TL1 | Opus. Talent search for employers and nonprofits (section 21), switches OFF (items 147 and 148) | — | a member who has not opted in is never found (a test); no rating, flag or reliability number reaches an employer (a test); a minor is never found (a test) |
| IM1 | The impact digest, the Impact panel and "Year in volunteering" (section 21) | E6 | at most one digest a month inside the email ceiling, with an opt-out (a test); views store no viewer identity (a test); every number traces to stored rows (a test) |
| F1 | Installable app: manifest, icons, an offline card for the next day, and the update rule of every project (an update check on return, a visible version line, redirects for old start addresses, a CI guard that fails when shipped files change without a new version) | F1 of `docs/SPRINT.md` | installed on an iPhone and on an Android phone, a new version arrives on return with nothing lost (an owner step on a real phone) |
| B7b | Every remaining page in the v3 look | B7 of `docs/SPRINT.md` (rest) | no template uses a pre-v3 part (a test) |
| DN1 | Impact and Donate page for donors: live totals (hours, days, nonprofits, members, benefits given and donated; no hour is given a money value, item 554) from the staff measures with no number under 10, the story and the partners; the Donate button OFF until the entity and a payment review exist (`donate_enabled`, item 153) | — | every total matches the staff measures (a test); `scripts/budget.py` passes |
| T1 | Translation sweep of every new string (Haiku) | T1 of `docs/SPRINT.md` | `i18n.py stats` shows 100% for Hebrew; the native review stays item 44 |
| RH1 | The owner's full test round in the sandbox (`docs/TESTING.md`, all seven test people, phone and computer), the fixes, and a re-test of each fix | — | every line passed or carries the owner's accepted note; the owner signs off in `docs/TESTING.md` |

## 15. Open owner decisions (asked at the slice that needs them, recommended option first)
1. Launch metros (SU1).
2. The character's name (decided 2026-11-24: Better Volunteer, the superhero every volunteer can be) and the globe on the Israeli site (TR2; the globe is still open).
3. The explainer: in-house animation now (recommended) or a commissioned voiced video (needs a budget).
4. Prices for sponsor slots and ad-free membership (S1, merged OFF).
5. The DRAFT numbers in this file.
6. Member-hosted community actions: not planned until item 86 and a liability answer.
7. The look, after B6 (section 17, decision 6).
8. Which held switches go ON at launch, after RH1 and counsel's answers (`docs/SWITCHES.md`).
9. Nonprofit sign-up has been open on both live sites since 2026-11-19 (`NONPROFIT_OPEN`). With nothing offered to the
   public before launch (section 17, decision 2), it stays open and unpromoted (recommended) unless the owner closes it.

## 16. The owner's request of 2026-11-24 (verbatim)
> Better Volunteer.
> You have a panel of experts in:
> apps development
> app design
> coding
> cyber security
> psychology
> behavior scientist
> gamer
> gamification
> social media
> non profit management
> corporate giving
> Layout and design
> user experience
>
> build a plan, interview me with questions
> make a prompt for me to give claude
> always before anything tell me which model to choose for the work that is to come and let me choose the model before we start the work. We want to be as effecient as possible and not waist tokens, we also need to make sure we build the best and most useful and helpful site for users who want to volunteer, volunteers who need to get discounts and rewards to be able to afford volunteering, nonprofits looking to connect and get high class volunteers, business to get customer retention and acquisition and it is a jobs program and a way to help people connect and build a volunteer life. the same way that facebook helps friends connect and linkedin helps employeers and employees connect better volunteer should help volunteers connect and find volunteer opportunities. it is also a place for volunteers to get endursed for skills and abilities that would be helpful to a nonprofit or for a potential employer to see and also volunteers can rate volunteer coordinators and orgs and also they can rate the volunteer and then there is the layer of the rewards, which start as 5% discount for the low buy in of one day of service but then the more they volunteer the higher the fruit level and each level entitles the volunteer to more benefits in the way of gift cards and what ever else is donated to the org for it to use and distribute.
> the distribution needs to also be organized and run smoothly with the user being able to choose from small chips with the logo of the company offer the benefit like the way the cc companies offer their users benefits and the same tax laws should be used for managing giving users benefits without running into tax liablities, but the same model is used that the credit card companies use to offer discounts and benefits to users. use the google maps contributor model as a model for gamification and user engagment to get them still involved. not sure if you know what I mean, but the email me to tell me how many people have seen the photos posted and how much it has helped, so same with bv and the users should get emails or posted on their profile page how much they are helping, how much their donated benefits are helping others or how much their volunteering is helping and also they get connected with people they met volunteering and start to build out more of a volunteer life and all the features and all the tools and searches and tools for searches and filters and all of the things we can offer all users we should and make this site the most useful tool out there for volunteer and as a jobs program to help people build the skills and get the endorsements they need to advance and also collect the rewards they need to help them get the things they need for life. The entire idea is to create a new sector where volunteers can get rewarded enough to get the things they need to live. a way around money so people could do good in their communities and get the goods and services they need to life without the money of it all.
> there also needs to be a way to test everything we are building and make sure it works amazing so we need to build the outline and scaffolding and then we need to make a sandbox or seperete environment for me to test everything to make sure it works so that when the different parties sign up they are using a workable and amazing site that we have tested and I want to have at least 5 users for testing and we need to test all the aspects of it
> THere is also a need to redo the design a bit and make it modern looking and make it user friendly and also make it inviting to use and the user should be able to easily customize it all.
> the settings should have a way to toggle or edit things, but also on the page, there should be an icon that pressed takes the user to a place where they can edit the images in their profile and hide and show different elements of their profile with the public or only with connections or only with certain connections and the user should be able to document their involvements in photos and journal posts and all that should be kept only for them to remember and share if they want only with their connections or with the public and it should all work like facebook in all that way, but like linkedin with the jobs program side and then like groupon or a diners club card for the rewards
> this should all be for the greater good and the site it to help people as much as possible so we need to make sure that is the top priority and we need to protect everyone involved and make sure they are never exposed or compromised in any way and there need to be safeties in place to make sure nothing bad only good comes from this site and we need to optomise for mobile but also for website but mostly for mobile
> we should use the logo we have an use it as much as we want. It should be a mascot and in the future if we change it we should make it easy and build it in a way that we can easily replace it with another if we need but hopefully we can use the logo forever. I like it and think it is a good mascot.
> I am interesting in suggestions and making this the best tool available to volunteers.
> There is a previous plan, not sure where we are with that, but we should integrate the new and old plan and work very mothodially in doing each task and setting up the next. we don't want to waist any tokens and we dont want to waist money with github so lets work in a way that manages those items and costs. we should also add features and choices and infistructure that will make this easier to build, cheaper to continue building and improving on improve on the experience for users and allow users to get everything they need in an easy and clear way with minimal scrolling and clicking to get what they need. something that looks amazing and is also attractive for donors to want to donated to.
>
> When the build is done and the site is done we can continue the logisics and register the nonprofit and get the correct tax status for donations to get tax credits or returns for donor and when that is all done then marketing and promotion and getting businesses signed up and then nonprofits and then volunteers

Answers the owner typed in the interview (verbatim): on the build order, "we will not offer this to any of the public
until it is all built so no really perference"; on employers, "the same way it works in linkedin".

## 17. Decisions (owner, 2026-11-24)
Interview held 2026-11-24 in a planning session (Opus); the owner chose each recommended option unless noted.
1. Model first: every session names the model its work needs before anything else and waits for the owner's choice;
   each slice row names one (section 14). Opus plans and takes the hardest rows, Sonnet builds, Haiku sweeps
   translations.
2. Nothing is offered to the public until everything is built (the owner's words in section 16), so the build order
   follows dependencies (section 14). The live sites stay as they are, and no outreach happens before launch (section 24).
3. The sandbox is a private test website (section 18).
4. Connections' updates: a calm list that ends when the member is caught up; no endless scroll and no ranking for
   attention (section 20).
5. Employers: "the same way it works in linkedin". Members opt in to be found and decide what employers see (section 21);
   built OFF until item 147. This changes `docs/VISION.md` section 8 ("no employer search") for members who opt in;
   ratings, flags and reliability never reach an employer, and records are never sold.
6. The redesign: one phone screen in each of the three looks of `docs/VISION.md` section 9 first (B6, trimmed); the owner
   then picks one. Chosen 2026-11-24 after B6: look A, Bright community (the three screens: `/styleguide/directions/a|b|c/`).
7. GitHub: trim CI and deploy once a day (CI1); the code stays private.
8. Registration and tax status start now, alongside the build (owner-led; section 24). This replaces "when the build is
   done" in section 16.
9. Testing: one full round by the owner at the end (RH1), chosen over the recommended rounds as groups finish; until then
   each session checks its own slice in the sandbox at 375 px with the test people (section 18).
10. The mascot: the owner's words on item 88 (`docs/PLAN.md`, plan v2): use the logo figure as the mascot now, built so
    another can replace it easily (section 22).
11. The aim beyond perks: "a new sector where volunteers can get rewarded enough to get the things they need to live".
    The benefit engine keeps the guardrails of `docs/VISION.md` section 11 until counsel answers item 149; the aim stays
    on record.
12. Not asked again, already decided: ratings and endorsements (2026-11-18), accounts 18 and over until counsel answers
    item 86, the opening order businesses then nonprofits then volunteers (2026-11-18), one deploy per country
    (2026-11-13), the base 5% and 20 fruit levels (2026-10-25).

The room, second sitting (new calls only; section 5 stands):
- QA lead (new seat): a seeded world with seven test people makes every slice checkable in minutes and keeps real people
  out of testing; one full rehearsal before launch.
- Security engineer: one audience rule for every page, list, search, email and export; sandbox tools impossible in
  production through two separate guards and a test; photos re-encoded without location; employers never see ratings,
  flags or reliability; identity checks for the people who run nonprofit and business accounts (ID1) once there is a
  budget.
- Psychologist: a private journal invites reflection, which supports well-being and coming back; recognition comes from
  real impact, never from comparison with others.
- Behavioural scientist: the Local Guides digest works because its numbers are specific, true and personal; one email a
  month; celebrate fresh starts (a new month, season or year).
- Social media lead: every share shows its audience before it posts; a calm list that ends; share cards are opt-in and
  never for minors.
- Gamer and gamification lead: the mascot is a companion with moments (welcome, level-up, empty states), not noise;
  collections (passport, badges) over leaderboards; levels never punish.
- Nonprofit manager: volunteer grants (a company gives per verified employee hour) and exportable hours for funders bring
  nonprofits in; rating volunteers needs a fair process: the volunteer sees each rating, can reply and can appeal.
- Corporate giving lead: logo chips sell an offer at a glance, and a report of new and returning customers keeps
  businesses; employee volunteering with volunteer grants is the largest proven market in this field (`docs/VISION.md`
  section 12).
- UX and layout: a bottom bar of five, edit in place behind one pencil, one primary action per screen, anything common
  within two taps at 375 px.
- App developer: redesign before building the many new pages, so no page is built twice; seed-first testing; the
  installable app with update delivery comes last (F1).
- Legal seat: Omer Hanegbi and Omri Siri; the new questions are items 147 to 153 in `docs/PLAN.md`.

## 18. The sandbox (SB1)
18.1 What it is. The same code at its own private address, with its own small database and image bucket, holding only
made-up people (example.com addresses made by a command, never a copy of production). Every page carries a "Test site:
made-up people" banner. Every held switch is ON, so the owner can try what production keeps OFF. No email leaves it: an
Outbox page shows each message the site would have sent. It is `noindex`, behind a shared password kept in Secret
Manager, and deployed only when a test needs it. Its price is read from Google's and Neon's pages and recorded in
`docs/OPS.md` before anything is created (expected $0 on the free tiers).

18.2 The seven test people (made-up; the owner asked for at least five).

| Test person | Who | What they exercise |
|---|---|---|
| New volunteer | adult, phone only, no hours yet | first steps, Find, sign-up, check-in, the first fruit |
| Seasoned volunteer | high fruit level, crew leader | perks and Donate, endorsements, the journal, the impact digest, Open to work |
| Teen volunteer, 16 | a minor (sandbox only) | every protection for minors: no adult messages, never public, never found by employers |
| Nonprofit coordinator | runs a claimed food bank | posting roles, verifying hours, the waiting list, rating and endorsing volunteers, Get help |
| Business owner | runs a café | the pledge, the business page, offers and the logo chip, Scan, the report |
| Company lead and employer | runs employee volunteering | team days, volunteer grants, job openings, talent search |
| Staff moderator | Better Volunteer staff | reports and hiding, claims review, the measures page |

Around them: nonprofits, days, roles, hours, businesses, offers, crews, journal entries and messages in both countries.
The sandbox runs with `BV_COUNTRY` unset, so Hebrew and right to left are tested in the same place.

18.3 Tools (sandbox only). Sign in as (one tap per test person, and a private link per person for friends who help);
Outbox; Clock (runs the daily jobs now: reminders, digests, recaps, expiries); Reset (rebuilds the made-up world). Each
tool answers 404 unless both the sandbox setting and the sandbox host are present; a test and a smoke check on the live
sites prove that production never serves them.

18.4 How later slices use it. Each slice adds its made-up data to the seed and its lines (test person, steps, expected
result) to `docs/TESTING.md`, then checks them itself at 375 px with `scripts/shot.py`. The owner runs the whole list
once at RH1 (decision 9).

18.5 Order. SB1 first builds the seed and the tools for local use (no cost, no GitHub minutes), then the private test
website (the go-live track's files: a workflow run by hand, a Cloud Run service and its database).

## 19. Profiles: audiences, the edit pencil and customisation (PV1)
- Audiences on every profile section and every shared item: Only me; Chosen connections (named lists such as "Family" or
  "Food bank crew"); Connections; Public. The professional side (section 21) adds Employers and Nonprofits.
- Connections are mutual, by request and acceptance. Suggestions come only from shared verified days (people you met)
  and crews; no contact-book upload; a silent block also ends the connection.
- Private by default: a first-run step offers a suggested setup (name, photo and level for Connections) that the member
  accepts or changes. A minor's item can never be Public, Employers or Nonprofits.
- The edit pencil: on your own profile one pencil opens edit mode in place. Each section shows its audience chip, a show
  or hide switch and move up or down; the photo and banner change in a sheet. Settings, Privacy lists every section and
  item type with its audience in one place.
- Customisation: banner, photo or a mascot avatar, an accent colour from a contrast-tested set, section order and one
  pinned highlight (a badge, a memory or a recommendation).
- Enforcement: one rule, `can_see(viewer, item)` in `services.py`, serves every page, list, search, email, sitemap and
  export, with a test for each audience and each viewer: visitor, member, connection, listed connection, employer,
  nonprofit, owner and staff.
- Split (owner, 2026-11-24): PV1a built the rule, PV1b the pages (connections, lists, the pencil and chips, Settings,
  Privacy, the first-run setup); customisation (accent colour, section order, show or hide, pinned highlight, mascot
  avatar) is PV1c. Owner decisions of PV1b: `apps/audience/NOTES.md`.

## 20. Memories: the journal, photos and the calm list (JR1, SO2)
- The journal: entries with text and photos, optionally tied to a verified day, a nonprofit or a crew; Only me by
  default; shared later to any audience; edited or deleted at any time; included in "Download my data" and deleted with
  the account.
- Photo safety: every file is re-encoded without location data (the existing media pipeline). Before a photo goes beyond
  Only me the member ticks "Everyone shown agreed". An opportunity marked "No photos" (shelters, health care, children)
  refuses photos tied to it. Report and staff hide apply (item 150).
- Memories: "One year ago today" on the member home.
- The calm list (decision 4): shared memories, recaps and nonprofit news from connections and followed nonprofits, newest
  first, ending with "You are caught up"; no ranking and no endless scroll.

## 21. Recognition, impact and the professional side (IM1, G11, TL1, RT1)
- Impact digest, the Google Maps Local Guides pattern (IM1): a monthly email and an Impact panel on the profile with
  verified hours this month and in all; the nonprofits' outcome lines for days attended ("you and 14 others packed 600
  meals"); how often the member's shared photos, memories, reviews and recaps were viewed (counts only, never who); how
  many members the benefits they donated reached; progress to the next fruit and quest; one suggested day. At most one
  email a month, inside the day's email ceiling, with an opt-out; "Year in volunteering" (E6) each December. Views are
  daily totals per item; no viewer identity is stored; the member's own views and bots are not counted (item 151).
- The professional side, the LinkedIn pattern (G11, TL1): verified hours by skill and cause, endorsements, accepted
  recommendations, badges, levels and certificates (PS1), each part with its audience, and a record link with an expiry
  (G11). "Open to work" lets verified employers find the member; "Open to nonprofit invitations" lets approved
  nonprofits invite the member to a role. Filters: skill, cause, verified hours and area, never age, gender, religion,
  origin or disability. Results show only what that audience may see. Employers message within a daily cap, the silent
  block applies, and minors are never found. Switches `employer_search_enabled` and `nonprofit_search_enabled` stay OFF
  until items 147 and 148.
- Ratings both ways: volunteers rate nonprofits and coordinators (live, C8). Nonprofits rate volunteers and may record red
  flags (RT1, the owner's design of 2026-11-18, legal items 6 and 16), with the panel's fair process (DRAFT): the
  volunteer sees each rating and flag and may reply, staff hear appeals, flags expire after 24 months, nothing is public
  or reaches an employer or a business, and nothing is recorded about a minor. Switch `volunteer_ratings_enabled` OFF.

## 22. The mascot as a replaceable kit (TR2)
- The logo's flying figure becomes the guide (decision 10). Everything about it lives in one folder,
  `static/brand/mascot/`, and one data file, `data/mascot.json`: the name, each pose's file, its alt text and its credit.
  Pages place it only through one template tag (for example `{% mascot "cheer" %}`); a test fails when any template or
  style sheet names a mascot file directly. Replacing the mascot means new files and a new data file, with no template
  change.
- Poses: the first ones are drawn from the B1 vector (wave, cheer, think, point), mirrored right to left, still under
  reduced motion; more follow, and an illustrator can later redraw them into the same kit.
- It appears in welcome and first steps, empty states, the level-up moment, the 404 page and the About explainer (TR3).
  The logo stays as B1 left it, and the brand rule in `CLAUDE.md` stands. Its name is Better Volunteer (the owner, 2026-11-24). Built in TR2 (`apps/mascot`, notes in its `NOTES.md`). Still open: the globe on the Israeli site (section 15, item 2).

## 23. Building economically: tokens and GitHub
- Model per slice (decision 1); one slice per session and one session at a time; a session reads `CLAUDE.md`,
  `docs/HANDOFF.md`, its row and the sections the row names, and at most 4 files per change.
- CI1: docs-only pull requests run no tests; one test run per push instead of two; a newer push cancels the older run;
  merges no longer deploy; one deploy a day at a fixed hour when `main` changed, plus a manual run for an urgent fix.
  Measured before: 278 billed minutes from 19 to 24 November, 202 of them on `main` (`tools/actions_usage.py`, outside
  the repository); CI1 records the after.
- The test website deploys only for a test; checks run locally (`scripts/check.py`, pytest) before any push.
- Seed-first: each slice adds its made-up data and test lines, so checking needs no manual set-up.
- Build once: pages built after B7a use the v3 parts, so no page is redesigned twice; no new dependency without a need
  the row names.
- Free first (section 4): any new paid service needs the owner's budget first.

## 24. After the build (owner-led; registration starts now)
1. Registration and tax status (decision 8): the plan in `docs/ENTITY.md` and the filing pack beside the repository
   (`BV-outreach/filing-pack/`); questions to Omri Siri. Once approved, apply for GitHub's nonprofit plan and Google for
   Nonprofits.
2. Counsel's answers for the held switches (`docs/SWITCHES.md`, `docs/LEGAL-DECISIONS.md`), then the owner's decision on
   each.
3. RH1: the owner's full test round in the sandbox, the fixes, and sign-off.
4. Launch in the owner's order: businesses, then nonprofits, then volunteers (`docs/OUTREACH.md`; the outreach kit lives
   beside the repository in `BV-outreach/`), one metro per country (SU1).

## 25. The audit of 2026-12-01 and its fix packages (owner, 2026-12-01)
The report is `docs/AUDIT-2026-12-01.md` (six experts; every finding carries its measured value or says unknown). Verdict on the owner's requirements: sites 100 percent separate, not met; the map as the only bridge, not met; a full calendar on both sites, not met; runs smooth, mostly met; fast, partly met; well designed, mostly met; gamified for every party, partly met.

Owner decisions (binding): (1) the country switch leaves the menus and one world map page is the only door between the country sites; (2) a link to the other country's nonprofit, day or profile forwards to the same page on that country's site and renders none of its content; (3) base camp means the plan files in this repository; (4) launch parties for incentives are volunteers, nonprofits, businesses, employers and cities, and schools and youth wait for counsel; (5) the fix packages run in the order A, B, C, D, E; (6) a worldwide day may appear on both sites, each from its own data file; (7) separate accounts per site, and the shared passkey identity (`config/settings/prod.py:39`) ends as part of package E.

| Package | Scope | Model | State |
| --- | --- | --- | --- |
| A. Separation code | Country filter on the Log hours form; `mine=1` on the month grid; the guard also covers `*_country` columns, with three probes; remove the "both countries" defaults; blank-country digest; country-aware sitemap in two-market mode; the 404 of the Israeli site's own browse page | Sonnet 5.5 | in progress in a parallel session, 2026-12-01 |
| B. Screens | Invite card width; cut menu labels at 375; "show more" on the verify list; `bdi` around Latin runs in Hebrew; no zone label on the Israeli site; the doubled "level"; amuta wording and the untranslated option on the nonprofit form | Sonnet 5.5 | in progress in a parallel session, 2026-12-01 |
| C. Speed | HTML compression on the live service; the Find hero text | Sonnet 5.5 | in progress in a parallel session, 2026-12-01 |
| D. Calendar | A per-country observance layer drawn on the grid and generated by rule; a rolling generator; a subscribe feed per country; the Israeli Calendar menu item | Opus 5.5 | in progress in a parallel session, 2026-12-01 |
| E. Bridge | Finish the country split so Israeli addresses on the USA host forward; one country on the USA service; remove the switch, the `/market/` route and the cookie; the Countries page becomes the world map door; the Israeli site forwards USA addresses; end the shared passkey identity | Opus 5.5 | in progress in a parallel session, 2026-12-01; built behind switches, the owner runs the deploy and data steps |

Next features per party (entries in `docs/PLAN.md`, owner request of 2026-12-01): volunteers (reachable milestones between level 5 and 10; a "your next day" email; a stamp for hand-logged hours; the lapse nudge, legal items 550 to 553); nonprofits (notice when a day changes; one-tap thank-you; "post again"; stale listings hide unless confirmed); businesses (growth numbers and window sticker, items 167 and 168; the offers wall with real seed businesses, items 154 to 158); employers (a printable verified hours certificate, privacy check by counsel; team challenges, items 174 to 178); cities (community goals are built and OFF, items 230 to 237; a city impact page from stored figures is new work). Schools and youth: waits for counsel (Omer Hanegbi or Omri Siri). A session that builds the roundtable-of-experts skill: later.

Still open for the owner: Hebrew from draft to live (until then `/he/` is `noindex`, `apps/core/seo.py:86-87`); the country split deploy steps of package E, with legal hold item 85 to Omer Hanegbi or Omri Siri.
