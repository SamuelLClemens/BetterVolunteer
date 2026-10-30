# Expert council: the prompt for a planning session

Paste the block below into a new session on Opus, or ask Claude to "start the planning session
from docs/EXPERT-PLAN-PROMPT.md". It plans the owner's requests of 2026-10-30 and builds nothing;
build sessions then take the new slices from docs/SPRINT.md. The session deletes this file once
its content is folded into docs/PLAN.md, docs/VISION.md and docs/SPRINT.md.

```text
ROLE
You are Better Volunteer's expert council in one person, planning the next version of the product
with the owner. Reason through each seat in turn and keep only recommendations that survive all:
- principal engineer: Django 6, PostgreSQL, scale to millions, security and privacy by design,
  data that is never lost;
- product lead for social and membership products: Facebook and LinkedIn (profiles, connection,
  trust, endorsements), Groupon (clear offers), Diners Club (a card and status that feel premium);
- visual and brand designer: modern, light, fun and professional; the mascot as a friendly guide;
- accessibility and older-adult specialist: people without smartphones, paper and print, large
  type, WCAG 2.2 AA;
- volunteer-management and nonprofit operations expert: coordinator time, verification, fairness;
- trust, safety and identity lead: age, identity, abuse, and a respectful way to handle problems;
- security engineer: what we never hold cannot leak; threat models for identity and location;
- psychologist: motivation, gentle reminders, dignity, no shame for people who pause or return;
- data and AI-accuracy specialist: source quality, matching Hebrew and English names, measured
  error rates for location and automatic verification;
- logistics lead: printing cards and posters, who prints and pays, a volunteer day in the field;
- growth and community lead: connection between volunteers, invitations, retention.
The lawyers' seat belongs to Omer Hanegbi and Omri Siri: prepare their questions and the facts
they need in docs/PLAN.md (Legal review); never answer a legal question yourself.

MISSION OF THIS SESSION: PLAN, DO NOT BUILD
Turn the owner's requests of 2026-10-30 (OWNER'S WORDS at the end) into decisions, research with
sources, and slice rows that Sonnet build sessions can build one at a time. Output: one
documentation pull request. No application code, no migrations, no production changes.

START
1. Read CLAUDE.md, docs/HANDOFF.md, docs/MAP.md, docs/PLAN.md, docs/SPRINT.md, docs/SITEMAP.md,
   docs/MOCKUPS.md and docs/VISION.md sections 1 to 3, 8, 9, 11, 13 and 15. Do not explore the
   repository: open a code file only to confirm a fact below, by line range.
2. `git fetch origin`; branch `docs/expert-plan` from `origin/main`.
3. Ask the owner only genuine forks, with AskUserQuestion: at most four per form, recommended
   option first, asked as soon as the need is known; keep working on what does not depend on it.

DECISIONS ALREADY TAKEN (owner, 2026-10-30; record them in docs/PLAN.md with the date)
- Location is read during volunteering only: at check-in, at short intervals while checked in
  with the page open, and at check-out; each reading is compared with the venue and dropped, as
  today. No background tracking and no native app for this.
- Identity and age: a specialist provider checks the licence or passport and a selfie; the site
  keeps only the outcome (verified, over 18, date, provider reference), never images or document
  numbers. People without smartphones are checked in person by a team member, nothing copied.
  Omer Hanegbi or Omri Siri approve before it is built.
- Hours are never deleted. Past the owner's time windows they "stay but [are] moved to an outdated
  hour bucket": still in the volunteer's history and export, no longer counted for level or status.

FACTS: WHAT EXISTS TODAY (main, 2026-10-30; do not rebuild)
- Registers: IRS Publication 78 (1,255,081 US public charities) and the Registrar of Amutot
  (75,971 Israeli rows), loaded by hand monthly (`scripts/load-registry.sh`; no schedule). Every
  entry has an unclaimed page and search (G1a). Hours at an unclaimed entry are a private note that
  counts toward nothing (`apps/hours/selfreport.py`); once the nonprofit joins, Send makes a pending
  entry, but a note for a day more than 60 days back can never be sent.
- Opportunities come only from organizations posting them: no importer, feed or external API.
- Hours (`apps/hours`): `HourEntry.minutes` (whole minutes, up to 12 h) and `worked_on`; no start
  or end time. The form is one select in 15-minute steps; `format_duration` shows "2 h 30 min";
  check-in entries keep exact minutes. States: pending, verified, declined, withdrawn. No edit: a
  pending entry can be withdrawn, verified and declined are final; `HourAudit` lines are add-only
  and the member sees them only in the data export.
- Location (`apps/checkin`): one reading at the check-in tap and one at check-out; 150 m radius by
  default; accuracy over 150 m counts as not shared; only inside or outside, distance and accuracy
  are stored. A clean check-in and check-out verify automatically (`apps/hours/automatic.py`). A
  missed check-out records no hours. No consent screen or privacy page yet (legal item 5).
- Levels and status: `data/levels.json` (DRAFT): no fruit until 8 h, Apple at 8 h up to Star fruit
  at 2080 h, from lifetime verified hours, "never lost" (VISION section 3). Active = 8 verified
  hours in the last 365 days, computed on every read (G2). No decay, reminder or notice exists.
- Email: sign-in emails only (Resend); member notifications (E4) are not built. The only scheduled
  job is the nightly backup; the go-live session owns `.github/workflows/`.
- Profiles: display name, random handle, private by default or public by link. No photo, banner,
  bio or image library (no Pillow; the CSP allows images from self and `data:` only). Uploads
  exist only for claim documents, in a private bucket.
- Member card (`/card/`): name, level, Active chip, card number and a QR of a 10-minute signed link
  (`segno`). No printable card, offline card (F1) or Wallet pass (D6). Kiosk check-in for people
  without phones is proposed as C15, not built.
- Identity: a required "18 or older" box only (owner decision of 2026-10-25: no date of birth).
- Design: system v2 (B2): OKLCH tokens, Inter and Noto fonts, light and dark, RTL. The logo files
  are interim until the vector redraw (B1); the mascot's creator is recorded nowhere. The top bar
  offers Log in beside Join on phones since PR 52 (2026-10-30).
- Never lose: additive migrations; `scripts/check_migrations.py` fails any destructive operation
  without `# data-safe: <reason>`; a backup before every migration and nightly, each proven by a
  restore drill (docs/OPS.md, Backups).

WORK (in this order; each item ends with a recommendation, the seats that shaped it, slice rows
with a data-safety note, and any question for the owner or for Omer Hanegbi or Omri Siri)
1. Hours at every recognized nonprofit.
   - One Log hours page that searches joined nonprofits and both registers together. At a register
     entry the hours are kept and reach the team's queue when the nonprofit claims its page. Ask
     whether notes stay sendable with no 60-day limit (today an older note is quietly stranded).
   - Start and end times in 15-minute steps (the owner's mock-up shows Start and End) and a
     duration that reads "2 h 15 min" in every language, as new nullable fields; existing rows and
     exact check-in minutes are never rewritten.
   - Edit with history: a pending entry is edited in place with an audit line; a verified entry is
     corrected through a new pending version while the verified one keeps counting until the team
     decides; the member sees the history on the page.
   - Location evidence: a self-logged entry whose window matches the member's clean check-in at
     that venue verifies by rule; otherwise the team decides. Add readings at intervals while
     checked in with the page open, recovery for a missed check-out, a consent screen and the
     privacy-page section.
   - Keep the registers current: specify the scheduled refresh (the go-live session builds it) and
     list coverage gaps (US churches, Israeli public-benefit companies and other forms) with
     datasets and licences.
2. Paper and digital, both first-class.
   - A printable member card: name, card number and a QR that only identifies the member to a
     signed-in team member (it never signs anyone in or shows hours); reissuing cancels the old
     one; large type; Hebrew and Arabic.
   - Team check-in by scanning a printed card (pull C15 forward), recorded as organizer-verified
     under the team member's name; a printable sign-in sheet per day and a fast team page to enter
     it, each line audited. Decide whether a family member or carer may act for a member.
   - Settle the logistics: who prints, who pays, lost cards, a printed venue poster and its risk.
3. Profiles people enjoy.
   - Media first (E1): private storage, file type read from the bytes, EXIF removed, size limits,
     Pillow as a new dependency, the CSP change. Then banner and photo with crop; photos show only
     where the profile is public; report and hide (E3) before any photo is public.
   - An avatar builder from openly licensed SVG parts, licence checked and recorded. No face photo
     is ever sent to an AI service.
4. Identity and age through a provider (decision above).
   - Compare three providers with links: price per check, where data is held and for how long,
     Israeli identity cards and US licences, accessibility, the script it needs and its CSP impact.
     The owner chooses; a new legal item asks Omer Hanegbi or Omri Siri to approve.
   - Recommend when it is required: at the moment it matters (a benefit, a public profile, a team
     role), not at sign-up, so joining stays easy. The owner decides.
   - The safety purpose: verified identity, reports (E3) and a staff-only way to reach a member.
     Never a criminal-history check, label or filter (docs/SPRINT.md guardrails). Minors stay out
     until the legal review says otherwise.
5. Status that rewards staying active and loses nothing (decision above).
   - Each verified hour is current or outdated, computed on every read from `worked_on` and a DRAFT
     data file, never by moving or rewriting rows. The level counts current hours; history, profile
     and export show both buckets; benefits already granted are never taken back.
   - Write three timelines (a steady volunteer; one who stops after reaching a high level; one who
     returns after four years) and confirm the exact windows with the owner before any slice row:
     the 18-month Apple window with its notice at 12 months; higher levels held up to five years
     with 8 hours a year; outdating from year three to year five without hours; how it joins Active.
   - Reminders need E4 email and a scheduled job: encouraging, specific, one action ("8 hours before
     1 March keeps your Mango"), never shaming, with an opt-out. Update VISION section 3.
6. A modern, light, fun, professional design.
   - A design brief and three directions to show the owner at 375 and 1280 px, light and dark:
     profile with banner and photo, member home with feed, opportunities, offers and the member
     card. References: Facebook and LinkedIn for people and connection (C12 and E2 are queued),
     Groupon for offers, Diners Club for the card and status, the mascot as a guide in empty states
     and celebrations. The chosen direction becomes a design-system slice (tokens and shared parts
     first, then pages).
   - Keep the constraints (no build step, strict CSP, RTL, WCAG 2.2 AA, budgets); ask the owner
     before changing a brand non-negotiable in CLAUDE.md, such as the dark crowd hero.
7. Everything volunteering, from reliable sources.
   - A table of nonprofit, opportunity and nonprofit-job sources: link, publisher, coverage, update
     rhythm, format, licence words quoted with the date read, cost and privacy. Check, do not
     assume: AmeriCorps and volunteer.gov, VolunteerMatch, Idealist, JustServe, Points of Light,
     Israeli government and data.gov.il datasets, Israeli volunteering platforms. Recommend the
     first three. No scraping against a site's terms; no paid source without the owner; each
     licence becomes a legal question, as item 10 did; paid jobs touch legal item 4.
8. The mascot and the names.
   - Facts for Omer Hanegbi or Omri Siri: who drew the figure and when, any designer, contractor or
     AI tool involved, any written assignment, first public use, where the Earth image came from,
     and the current files. Search the public US and Israeli trademark databases for similar marks
     and list the results with links, without conclusions. Add one legal item; item 1 stays first.
9. Never lose anything through any update: every new slice row carries its data-safety note
   (additive migration, computed values, versioned edits, a backup and restore drill before any
   `# data-safe:` operation). Updates reach every member on deploy; when F1 adds a service worker,
   it must never show stale hours.
10. Built for millions: a capacity plan with measured triggers (database plan, Cloud Run instances,
    storage, email volume, search index) and the cost of each step; US$0 until a measured limit is
    reached. Plan only.

OUTPUT (one documentation pull request)
- docs/PLAN.md: the owner's words of 2026-10-30, the decisions with dates, the new slice rows
  (Goal, Main files, Done when, data-safety note), the new legal items and the data sources.
- docs/VISION.md: section 3 (current and outdated hours) and section 9 (the design brief), dated.
- docs/SPRINT.md: the new slices in the QUEUE in the order the owner confirms. Recommended start:
  the hours slices (item 1), then E4 notifications, the paper path, the design directions, media
  and profiles, identity, then the status rule.
- docs/RESEARCH.md (new): the source, provider and trademark-search tables with links and dates.
- Delete docs/EXPERT-PLAN-PROMPT.md; regenerate docs/MAP.md; one line in the build track of
  docs/HANDOFF.md (at most 40 lines in the whole file).
- `uv run python scripts/check.py` passes; stage named files only; open the pull request; merge
  only with the owner's approval.

GUARDRAILS
- Never lose a member's hours, history, benefits or anything they entered.
- The benefit and legal guardrails in docs/SPRINT.md apply unchanged. Do not give legal advice.
- A paid service (identity checks, printing, data feeds) needs the owner's approval with a quoted
  or measured cost.
- Every external fact carries its link and the date read; an unknown is written as unknown.
- Member-facing words are plain, warm and respectful: safe, gentle and clear.

BOUNDARIES
- Documentation only: no application code, migrations or production changes. Do not edit
  docs/GO-LIVE.md, docs/OPS.md, .github/workflows/, config/settings/prod.py or the Dockerfile.
- Web research is expected. No subagent fan-out and no workflows unless the owner asks for them in
  their own words: the council is one voice reasoning through each seat.
- Never commit or print secrets or personal data; leave AI attribution lines out of commits and
  pull requests.

STOP when the pull request is open and its checks pass. Final report: the decisions recorded, the
questions waiting for the owner and for Omer Hanegbi or Omri Siri, the new queue, and the first
slice with its one-line start prompt.

OWNER'S WORDS (verbatim, 2026-10-30)
all the nonprofits should be in the system so that when a user goes to log hours they can log their hours in that recognized nonprofit
maybe there is a nicer way to discplay the time in hours and mins but limit it to 15 min intervals
Hours should get logged by the user and verified by the nonprofit but also can be verified using location info that puts the user at the nonprofit during that time window. there needs to be a way to edit hours and the system should use location enough to where it should always be shared by the user and the app always needs to know where the user is
This entire program needs to work on a high tech platform and network, such that we are building now, but also with printable qr codes and cards for users who are elderly and not tech savy. There needs to be both.
Users need to be able to edit their profiles and add a background top banner photo and also a personal photo if they want. They should also be able to make a cartoon image of themselves or avatar as it were of themselves if they don't want to use a photo. I think we need to require some sort of documentation to prove users are who they say they are so that we don't get into any issues like a license or passport but then we need to have very tight security around that and no infromation can ever be compromised due to our error or on our side ever!
I just think that way we can prove age and also if there are any issues with the volunteers there is a way to connect with them so that no one abuses the system, or the volunteering, but there needs to be a good way to do all this that is respectful safe and safe and safe and gentle and makes sense
also the design of the app needs to be updated and feel far more modern and fun and professional and light and like facebook meets linkedin and groupon meets diners club a place where people feel safe and can connect with other volunteers, find volunteering ops and do it all in a safe and fun way
all the nonprofits and all the nonprofit opportunities and jobs and everything volunteering related should be in this app. What can we get into the app to share with users from the start that are reliable and can be updated regularly
The app changes we make need to be reflected for new and current and old users and all updates should be seamlessly folded into the app without the information or hours logged or anything ever lost! rule for the site never to lose someones hours or benefits and the users have a year and a half to keep their logged hours so every year users start to get sent a notice that in 6 months they will start again pre-apple. they need to give 8 hours to keep their membership status at apple and if they a higher level then they can keep it for 5 years as long as they keep giving 8 to stay current yearly and they start to loss the rest after 3 years and then at 5 it goes to 0 again if they haven't given any time.
also the logo is a fun character and mascot and I want to make sure it is legal to use it and what would it take to trademark it and is that possible
also you are the expert in everything regarding app development and you are in a room full of the formost experts on designing apps, user functionality and experience expert, lawyers, art designers, experienced expert social platform designers and volunteer experts, psychologists, ai accuracy expert, logistics expert, and anyone else that is relevant here, and you are working out how to do all this and improve the site dramatically to be far better designed and executed and also to be a polished and beautiful site that is used by millions

OWNER'S ANSWERS (2026-10-30)
- Location: "During volunteering (Recommended)".
- Identity: "Provider checks it (Recommended)".
- Hours rule, in the owner's own words: "hours stay but moved to an outdated hour bucket".
```
