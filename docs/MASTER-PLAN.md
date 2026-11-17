# Better Volunteer — master plan (owner's request of 2026-11-13)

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
Two lanes run at once and never touch the same files; when two slices must, they are stacked. Lane 1 (countries): X1,
CS1, CS2, CS3, CS4. Lane 2 (product): OP1, FD1, SU1, TR1, NP2, MS1, ME1, GM1, SO1, SO2, BZ1, SO3, BZ2, BZ3, GM2, NP3, then TR2
and TR3 (after item 20), then PS1. The older queue in `docs/SPRINT.md` continues afterwards, minus what these absorb.
The go-live track (its own session; it owns the workflows, `docs/OPS.md` and production settings) takes SR1 to SR3
after GO-LIVE phase 8; SR3 and any lane 1 slice that edits `.github/workflows/deploy.yml` or `apps/core/` are stacked. MS1
merges before `BV_INVITE_ONLY=0`.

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
| SO2 | Recaps, kudos, day chat, follows | E2 (part) | a recap appears within 2 hours of check-out; chat closes on time; a minor never sees an adult's message (a test) |
| BZ1 | Businesses that give back: directory, badge tiers, window sticker | — | a pledged business appears in its metro with its tier |
| SO3 | After-good socials with partner businesses | — | a business hosts a social linked to a day and the recap invites the crew |
| BZ2 | Company volunteering workspace | D5 | an employee joins by work domain, a nonprofit accepts a team day, the report hides cells under 10 |
| BZ3 | Business analytics and sponsorship | G8, G9 | new and returning redemptions show with cells under 10 hidden; every sponsored item is labelled |
| GM2 | Community goals and seasons | — | a metro thermometer resets monthly and names its sponsor when sponsored |
| NP3 | Get help: services on pages and a search by need | — | the search works signed out, records no analytics and shows the country's crisis lines |
| TR2 | Character companion | B1 (part) | starts after item 20 or an original redraw; eight poses in use; mirrored right to left |
| TR3 | About explainer | — | plays in English and Hebrew, captions are translatable, reduced motion shows stills, `scripts/budget.py` passes |
| PS1 | Credentials and the Passport | C11, G11 | an Open Badges 3.0 credential verifies; a credential from one country unlocks the visiting tier in the other (test instances) |

## 15. Open owner decisions (asked at the slice that needs them, recommended option first)
1. Launch metros (SU1).
2. The character's name and the globe on the Israeli site (TR2).
3. The explainer: in-house animation now (recommended) or a commissioned voiced video (needs a budget).
4. Prices for sponsor slots and ad-free membership (S1, merged OFF).
5. The DRAFT numbers in this file.
6. Member-hosted community actions: not planned until item 86 and a liability answer.
