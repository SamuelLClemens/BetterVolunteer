# Legal decision sheet for the project owner (2026-11-11)

Purpose: one place where each open legal item is stated as a question, with what it gates and what is live today. Source of every item: the "Legal review" sections of `docs/PLAN.md` (numbers as there). This sheet recommends no answer and states no legal conclusion.

## Note on authority

- The owner states that Omri Siri has delegated sign-off authority to the owner. That statement comes from the owner. This sheet and the repository hold no written confirmation of it.
- Written confirmation from Omri Siri should be filed beside this sheet (for example in `docs/`, without personal data beyond the name and date) before any answer below is recorded.
- The organisation's rule is that legal questions are referred to Omri Siri or Omer Hanegbi. Build sessions do not decide any item.
- Answers are recorded in the Decisions table at the end. A separate step then records them in `docs/PLAN.md` and switches parts on.

## How to read an item

- Question: the question as written in the plan. Where the plan lists "Yes or no" sub-questions, they are copied as lettered parts.
- Gates: the switch, file or setting, with the steps from the NOTES files and `docs/OPS.md`. Every switch change goes through a branch and a pull request, never directly to `main`.
- Live today: measured against `data/*.json`, `data/languages.json` and `.github/workflows/deploy.yml` at origin/main on 2026-11-11.
- Facts: what bears on the question, with references.
- Item 66 does not exist in `docs/PLAN.md`, `docs/RESEARCH.md` or any NOTES file (numbers 45 to 65 are the last defined). Items not on this sheet: 1 to 4, 7, 8, 10 to 12, 14, 15, 17 to 20, 22, 23, 25 to 32, 34, 35 (outside the scope given for this sheet; read them in `docs/PLAN.md`).

## Group 1. Location

### Item 5 (location parts: C5 map tiles, C7 check-in position) and Item 33 (H4)
- Question (item 5, C7): confirm that derived data is acceptable (inside or outside, distance in metres, phone accuracy), its retention, whether the check-in notice needs consent wording, and whether hours verified automatically by the geofence are a record we may hold.
- Question (item 5, C5): confirm the privacy notice wording for the map, or whether to proxy or self-host the tiles before launch.
- Question (item 33): (a) confirm the consent screen and privacy page wording, and that one tap on "Allow location and check in" is valid consent; (b) decide whether a withdrawal of agreement must be possible in the app and how it is recorded; (d) confirm the reading counts are acceptable evidence and their retention; (e) confirm hours verified by a named rule with no person are a record we may hold.
- Gates: no switch. Values are in `data/checkin.json` (DRAFT: 10 minutes between readings, 10 minutes recover margin, 0 outside readings allowed). A change is a data edit through a pull request. Consent wording version: `consent.TEXT_VERSION` "1" in `apps/checkin`.
- Live today: live. Consent screen at `/opportunities/<id>/location/`; without agreement every position is dropped unread and the hours go to the team. The map loads tiles from `https://tiles.openfreemap.org` on the opportunities page only (`apps/events/NOTES.md`).
- Facts: `apps/checkin/NOTES.md` (H4); `docs/PLAN.md` items 5 and 33. The readings are compared with the venue and dropped; kept are counts of readings inside, outside and unusable and the time of the last inside reading. The table `LocationConsent` is add-only and deleted with the account. There is no in-app button to take agreement back.

### Item 21 (H4; extends item 5, C7)
- Question: confirm the consent wording, the privacy page section, retention (until the account is deleted, as today) and whether hours verified by this rule are a record we may hold.
- Gates: same as item 33 above. No switch.
- Live today: live. While checked in with the page open and on screen the position is read every 10 minutes, compared and dropped; a missed check-out may end at the last inside reading, within 10 minutes (`apps/checkin/NOTES.md`).
- Facts: `docs/PLAN.md` item 21 and item 33(d) to (f).

## Group 2. Photos and images

### Item 24 (E1, E1b, AV1)
- Question: confirm retention, the report and hide process (E3), what a photo showing another person needs, and that the CC0 avatar parts need no attribution (the site records it anyway).
- Gates: repository variable `IMAGE_BUCKET` (`docs/OPS.md`, images section). Off (rollback): `gh variable delete IMAGE_BUCKET --repo SamuelLClemens/BetterVolunteer`, then run the `deploy` workflow; stored files and rows stay and members see nothing. On: set the variable and run `deploy`. A value set by hand with `gcloud run services update` is removed by the next deploy.
- Live today: on since 2026-11-04 23:54 UTC (bucket `gs://bv-images-4817`, europe-west1, public access prevention enforced, soft delete 7 days). The go-live session switched it on with items 37(c) and 38 still open (`apps/profiles/NOTES.md`, `docs/HANDOFF.md`).
- Facts: images are re-encoded without metadata, public only on a public profile and reportable; a removed image is deleted after a 7-day soft delete. Avatar parts: `docs/RESEARCH.md` section 3.

### Item 36 (E1; `data/media.json` DRAFT; extends 24)
- Question: (a) confirm the on-screen wording that the upload is re-encoded and EXIF dropped; (b) confirm 7 days of soft delete and that nobody restores a deleted image except to answer a legal request; (c) confirm that keeping the removal row (kind, size, created, removed) until the account is deleted is enough; (d) confirm the caps (6 kept, 20 sent in 24 hours; DRAFT); (e) confirm there is no virus scan.
- Gates: `IMAGE_BUCKET` as above; caps in `data/media.json`.
- Live today: live with the bucket.
- Facts: `apps/media/NOTES.md`; `docs/PLAN.md` item 36. Only a new JPEG of at most 2048 px is stored; the original upload is never stored; the nightly database backup holds no images.

### Item 37 (E3a; `data/safety.json` DRAFT; extends 15, 16, 36)
- Question: (a) confirm who sees what (reporter's email visible to staff in the admin; reporter never told to the reported person; whether a reporter must be told the outcome); (b) confirm the reason list and whether a faster path or named contact is needed for a child's picture or an illegal image; (c) confirm the wording shown to an owner when staff hide something, and whether an appeal or reply must exist before a profile photo can be public; (d) confirm retention of reports, hide lines and staff notes (kept with no end date, add-only) and whether a deleted reporter's note must go; (e) confirm which staff may view a reported image; (f) confirm the limit of 10 sends per member per day; (g) confirm that hiding does not remove the name and level from `/people/` for members who both opted in.
- Gates: no switch; limits and reasons in `data/safety.json`.
- Live today: live. The site has no contact path; the page says a reply is not built yet.
- Facts: `apps/safety/NOTES.md`; `docs/PLAN.md` item 37.

### Item 38 (E1b; extends 15, 24, 36, 37)
- Question: (a) confirm the crop-page wording and whether a tick box or notice at upload is needed; (b) confirm that a photo is public to anyone with the link while the profile is public, what a photo of another person or a child needs, and that minors stay out; (c) confirm that the photo is the `og:image` of a public profile, so a platform that fetches it may keep a copy we cannot delete, or whether the logo should always be used; (d) alt text is the display name; (e) confirm sizes (640 px, 1500 px) and that nothing is analysed; (f) decide item 37's appeal question before the bucket is on in production.
- Gates: `IMAGE_BUCKET` as above.
- Live today: live, with (f) still open when it was switched on.
- Facts: `apps/profiles/NOTES.md` (E1b); text in `apps/profiles/templates/profiles/picture.html`.

## Group 3. Ratings and endorsements

### Items 6 and 16 (C8; `data/ratings.json` DRAFT)
- Question (item 6): ratings and endorsements, including access rights (the rated person's access to data about them).
- Question (item 16): (a) confirm a first name on a public review and its retention (kept until the writer withdraws or deletes the account; staff may hide; one public reply kept with it); (b) confirm coordinator ratings (private; public only as an approval share from 5 ratings) and whether a volunteer may be guessed from a note when ratings are few; (c) confirm the endorsement wording and whether the nonprofit may be named (now never named on a public profile); (d) reports of a review are kept with it until deleted; (e) the "Reviewer" badge and a reviews tile are not built because the vision says reviews are never rewarded: the founder decides.
- Gates: no switch recorded in `apps/ratings/NOTES.md`; threshold and limits in `data/ratings.json`.
- Live today: reviews, coordinator ratings and endorsements exist as built (PR 36).
- Facts: `apps/ratings/NOTES.md`; `docs/PLAN.md` items 6 and 16; `docs/VISION.md` sections 7 and 11. Peer endorsements are not built.

## Group 4. Nonprofit door

### Item 55 (L8a; extends 1, 2, 5, 7, 10, 42; switch `BV_NONPROFIT_OPEN`)
- Question: (a) May sign-up open for people who come in at the nonprofit door while volunteer and business sign-up stay by invitation, and before the privacy notice and terms of item 42 are approved? Yes or no. (b) The door is only a choice on the Join form (`as=nonprofit`); nothing checks that the person runs a nonprofit; the account can also volunteer. Confirm acceptable, or say what must be checked first. (c) Confirm the claim wording reads the same on `/nonprofits/` ("I work here", "We check the register and review every claim before the page is handed to you", "Better Volunteer has not checked these entries").
- Gates, on: `gh variable set NONPROFIT_OPEN --body 1 --repo SamuelLClemens/BetterVolunteer`, run the `deploy` workflow, then fetch `/en/nonprofits/` (the button reads Register your nonprofit) and `/en/join/?as=nonprofit` (no invitation note). Off: `gh variable delete NONPROFIT_OPEN --repo SamuelLClemens/BetterVolunteer` and deploy (`apps/orgs/NOTES.md`, `apps/accounts/NOTES.md`).
- Live today: off. A registration still waits for staff approval whatever the switch says.

### Item 56 (L8a; `data/nonprofit_door.json` DRAFT; extends 2)
- Question: (a) May the site state a review target to a registrant, in these words ("We aim to answer by <date>", then that it is taking longer once past)? Yes or no. (b) Is "aim" enough, or must no date be given?
- Gates: `review_target_working_days` in `data/nonprofit_door.json`; setting 0 removes the date and keeps the three steps. A pull request changes it.
- Live today: live with 2 working days (weekend by country; holidays not counted).

### Item 57 (L8a; staff review screen `/review/`; extends 5, 10)
- Question: (a) Confirm that a staff reviewer may see the registrant's email address for this purpose and that the register's answer may be kept with the registration (`RegistryClaim`). (b) Confirm that the note shown to the team is enough of a reason for a refusal.
- Gates: no switch; access needs staff status or `orgs.change_organization`.
- Live today: live, staff only, never indexed or cached, English only; a refusal needs a note of at most 300 characters.

### Item 58 (L8a; recurring days; extends 4, 7)
- Question: (a) Does a nonprofit listing days up to a year ahead, each with its own sign-up, need anything in the terms? (b) Volunteers are never signed up to a repeat automatically (a statement, no yes or no).
- Gates: no switch; `apps/events/recurrence.py`. Only an approved nonprofit can post.
- Live today: live. Every repeat is an ordinary separate day; at most 100 upcoming days in all.

## Group 5. Languages

### Items 44, 63 and 64 (L5b; `data/languages.json`)
- Question (item 44, Hebrew): confirm before it goes live that a Hebrew reader who can judge legal text has checked that Hebrew says what English says in: (a) the location consent and privacy page, including the GoatCounter sentence; (b) the waiting list consent and removal wording; (c) "I accept the 5% pledge terms above." and the no-cash-value and no-tax-receipt lines; (d) retention wording for proof documents and pictures; (e) the report and hide wording. Also: may a Hebrew text be live while the English legal pages of item 42 are not yet approved?
- Question (item 63, Russian and Arabic): the same checks by a native reader; whether the Arabic fruit-level wording and the six plural forms read naturally; whether Russian and Arabic should be offered to visitors in the United States (`data/markets.json`).
- Question (item 64, Spanish and Simplified Chinese): the same checks; (a) neutral Latin-American Spanish with tú for United States readers; (b) whether Traditional characters are wanted for any market; (c) a font decision for Chinese measured against `scripts/budget.py`; (d) whether Spanish and Chinese are offered to visitors in the United States.
- Gates (Hebrew; the same for the others, `apps/core/NOTES.md`, "Carried from L5b wave 1"): on a branch, set `"he": {"status": "live", "reviewed_on": "YYYY-MM-DD"}` in `data/languages.json` (the review date, never a name); update `test_the_shipped_files_agree_and_only_english_is_live_until_l5b_has_translated_hebrew` in `apps/core/tests/test_language_gating.py` and the two-live-languages lists in `test_robots_sitemap.py` and `test_search_share.py`; run `uv run python scripts/check.py` and `uv run pytest`; after the merge read `guards` and `deploy` on `main`, run `python3 scripts/smoke.py https://bettervolunteer.org`, then check `/he/`, `/sitemap.xml` and the language menu. Off: set the status back to `draft` and remove `reviewed_on`. `scripts/check_i18n.py` fails a live language with an untranslated or fuzzy string or no review date.
- Live today: only English is live. he, ar, ru, es and zh-hans are `draft` with no `reviewed_on`: reachable by address with `noindex`, in no menu, hreflang or sitemap.
- Facts: all texts are machine drafts (Haiku), no native review. Catalogue counts: he 1,863 of 1,863; ru, ar, es, zh_Hans 2,029 of 2,029 (`apps/core/NOTES.md`). The tagline "Amplify Your Altruism" is translated in each draft while `CLAUDE.md` says the tagline stays: the owner decides (not a legal item). No Chinese web font is shipped.

## Group 6. Link-out, feeds and open lists

### Item 59 (R1a national days; `data/national-days.json` `enabled`)
- Question: (a) May the site list another body's dated event this way, in the United States and in Israel? Yes or no. (b) Is typing public facts by hand different from automated collection, given that some organisers' terms bar copying (Points of Light's do)? Yes or no. (c) Must we tell an organiser before listing, and is a removal time of 2 working days right? Yes or no.
- Gates: `"enabled": true` in `data/national-days.json`, pull request, merge; rollback is the same edit to false (`apps/pages/NOTES.md`). The page `/other-opportunities/` answers 404 while this file and `data/external-links.json` are both off; with one on, only its part shows.
- Live today: off. Five dated moments typed by a build session from the organisers' own pages; nothing collected automatically.

### Item 60 (R1a naming and linking platforms; `data/external-links.json` `enabled`)
- Question: (a) May the site name these platforms (Idealist, Points of Light Engage, JustServe, volunteer.gov; Ruach Tova, the Israeli Volunteering Council) and link to them without an agreement? Yes or no. (b) The Red Cross terms list "deep link" among barred methods; ours are ordinary links and none to a Red Cross page: confirm. Yes or no. (c) Does naming a platform imply endorsement, and is the line "run by other organizations, not by Better Volunteer, and we have not checked them" enough? Yes or no.
- Gates: as item 59, in `data/external-links.json`.
- Live today: off. Links open in a new tab with `rel="noopener nofollow"`; no logos, no copied text.

### Items 45 to 50 and 65 (R1b calendar feeds; switch `enabled` in `data/external_feeds.json`)
- Gates (`apps/external/NOTES.md`): counsel answers items 45, 47 and 49 (and 46, 48, 50, 65), then a pull request sets `enabled` true; rollback the same way. Off: the dashboard link and page (404), the Calendar and Explore layer, the gate count and the refresh command all do nothing; rows stay. Scheduling is not set up: go-live adds a Cloud Run job `bv-refresh-feeds` beside the two jobs of `daily-jobs.yml`, only after the switch is on (`docs/OPS.md`, "Daily jobs"). Limits (1 MB, 10 s, 3 redirects, 2,000 events, 20 h between reads) are in the same file.
- Live today: off (`enabled` false). Not tried against a real calendar host.
- Item 45 (licence and authority): (a) Is the owner's or admin's act of typing the address enough to license that use, or must the form show a licence sentence and record agreement? Yes or no. (b) Is an approved claim enough proof that the person may bind the organisation? Yes or no. (c) Do the terms of calendar-hosting platforms (SignUpGenius, Galaxy Digital, HandsOn Connect, Google Calendar) bar an organisation exporting or republishing its own sign-ups, and does that stop us? Yes or no. Facts: `docs/RESEARCH.md` section 6.2 (vendor terms not verified).
- Item 46 (reading the address): (a) Is fetching a public address an organisation gave us acceptable without checking its robots.txt? Yes or no. (b) May the user agent (`BetterVolunteerCalendarBot/1.0`) carry the site's address? Yes or no. (c) A calendar private to its host (secret in the address) could be typed in: confirm we never show the address publicly and may store it. Yes or no. Facts: `netguard.py` allows https, port 443, public hosts only, no cookies.
- Item 47 (labels, safety, insurance; extends 13): (a) Is the wording "Listed from <organisation>'s own calendar. Better Volunteer has not checked this day, and hours here are not verified by us." enough in the United States and Israel? Yes or no. (b) Does listing an organisation's own day make us a referring body for Israeli volunteer insurance? Yes or no. (c) Must the card warn about minors or waivers? Yes or no.
- Item 48 (takedown): (a) Which public removal contact and time (DRAFT 2 working days) are needed, and do we need a designated copyright agent in the United States or a notice procedure in Israel? Yes or no. (b) May a removal request be kept as a hidden row so a later import does not bring the day back? Yes or no.
- Item 49 (privacy of listings; extends 5): (a) Confirm that storing no organiser names, emails, phone numbers, images or raw feed, with location text and summary kept as plain text (summary at most 300 characters), is enough. Yes or no. (b) A day marked private or cancelled leaves at the next read, at most a week if the feed is unreachable: acceptable? Yes or no. (c) May the typed address be exported with the organisation's data on request? Yes or no.
- Item 50 (markets and own pages): feeds of an organisation outside Israel and the United States are refused; public or municipal calendars are imported only if the owning organisation types the address. Confirm no licence question arises. Yes or no.
- Item 65 (counting; `external_days_count_toward_gate` in `data/launch.json`, DRAFT true): (a) Is it fair to say "volunteer days" in the menus when some are listed from other calendars? Yes or no. (b) Do the business-facing pages need to say that some days shown to volunteers are not verified here? Yes or no.

### Items 51 to 54 (L7 further open lists; `data/registry_lists.json`; research `docs/RESEARCH.md` section 7)
- Gates (all four, `apps/orgs/NOTES.md`), in this order: (1) re-read its licence line in `docs/RESEARCH.md` section 7 (re-point `SCHOOLS_URL` and `LIBRARIES_URL` in `us_public.py` at the current file); (2) the item answered yes; (3) set `"enabled": true` for that key in `data/registry_lists.json`, merge, let the deploy finish; (4) `PROJECT_ID=bettervolunteer-prod-4817 bash scripts/load-registry.sh US --source=nces_schools` (or `imls_libraries`; `IL --source=il_authorities` or `il_schools`). The command refuses a list that is off and names its item. Off: set `enabled` false; loaded rows are not removed by that edit alone (no removal step is recorded in the NOTES).
- Live today: all four off. Each list, once on, has pages with no "I work here" button.
- Item 51, `nces_schools`: (a) May the site list every open public school of the NCES Common Core of Data directory (name, city, state, NCES school ID; no address, phone, website or person), on the NCES statement that the information is in the public domain? Yes or no. (b) Is the citation line "National Center for Education Statistics, Common Core of Data (US Department of Education)" enough? (c) The file offered is the preliminary 2025-26 one: may a preliminary file be shown? (d) Confirm no claim button and no hours counted for it.
- Item 52, `imls_libraries`: (a) The IMLS pages say the public-use files are available without restriction and the documentation says citation is required: may the site list public library systems (name, city, state, IMLS key) on that basis? Yes or no. (b) Confirm "Public library" as the label for systems, not branches. (c) Confirm that systems outside the federal-state definition (207 in FY 2024) and temporarily closed ones are left out. (d) No claim button.
- Item 53, `il_authorities`: (a) The dataset `municipal-authorities` carries the licence "Other (Open)" with no text: does the general data.gov.il licence apply, and is "National Digital Agency, local authorities (data.gov.il)" the right attribution? Yes or no. (b) The corporate number is not read. (c) No claim button.
- Item 54, `il_schools`: (a) The dataset `mosdot_edu` shows "License not specified": may we rely on the general data.gov.il licence, or must we ask the Ministry for written permission first? Yes or no. (b) It lists schools, kindergartens and day-care centres together and the loader cannot leave the children's institutions out: may the names of kindergartens and day-care centres be listed? Yes or no. (c) No claim button, no coordinates, no person read.

## Group 7. Pages, terms, waiting list and counter

### Item 42 (L6b public pages; `data/about.json`, `data/legal.json`, both DRAFT; extends 5, 7, 13)
- Question: approve a privacy notice covering email, name, hours, reviews, ratings, endorsements, proof documents, notices, images, logs and the processors (Google Cloud, Neon, Resend, OpenFreeMap, Cloudflare DNS); terms of use including rewards and the pool; an accessibility statement for Israel; the contact and entity details.
- Gates (`apps/pages/NOTES.md`): five pages (`/about/`, `/terms/`, `/accessibility/`, `/contact/` and the full privacy notice sections) each need their own `enabled` switch true AND complete data (`public.is_open(name)`): fill the file from the approved text (`version`, `approved_on`, `approved_by`, at least one section), set `enabled` true, open a pull request, merge. Rollback: the same edit to false.
- Live today: all off. A closed page answers 404 and is in no footer link or sitemap. `/privacy/` keeps its live location part. Contact messages, when the form is on, are read by staff in the admin; nothing is emailed; retention of messages and the processor list are open inputs to this item.

### Item 39 (L1 waiting list; `data/waitlist.json` DRAFT; extends 5)
- Question: (a) Confirm the consent wording and that one double opt-in email is enough, in Israel and the United States, to send the invitation later. (b) Confirm retention (unconfirmed entries purged after 30 days; confirmed kept until invited, removed or joined). (c) Confirm that anyone may remove an address by typing it, with no email check and the same answer either way. (d) The public count by door shows no personal data. (e) Confirm the honeypot and rate limits, which are not a CAPTCHA, are enough.
- Gates: no switch; wording and limits in `data/waitlist.json`.
- Live today: live at `/waitlist/`. No IP address is stored with an entry.

### Item 40 (L5a, L7; extends 10, 26)
- Question: (a) Does the functional cookie `bv_market` (holds IL or US, written only after a press of a country button, 180 days, HTTPS-only, `HttpOnly`, `SameSite=Lax`) need a notice, and is 180 days acceptable? (b) Confirm a public list of the registers' names (browse pages, `noindex`, with the line "Better Volunteer has not checked these entries") is acceptable, including a church name showing faith or an endowment bearing a person's name. (d) Confirm the totals line "Listed from the official registers" does not read as a claim that these organisations are members, verified or have endorsed us. (c) New open lists: items 51 to 54.
- Gates: cookie lifetime `cookie_days` in `data/markets.json`; browse pages have no switch.
- Live today: live. Totals line hidden while no register is loaded; it never says "nonprofits" or "members".
- Facts: `apps/core/NOTES.md` (L5a); `apps/orgs/NOTES.md` (L7).

### Item 41 (L6a business pages; `data/business_offer.json` DRAFT; extends 7, 12)
- Question: confirm that the founding-partner wording, the "Sample" labelling of screenshots from a seeded database and the real counts shown to businesses do not read as a promise of customers or volunteers.
- Gates: counts and floors in `data/business_offer.json`; no switch recorded.
- Live today: live (`apps/pages/NOTES.md`, L6a).

### Item 43 (visit counter; `data/analytics.json` DRAFT; extends 5, 42)
- Question: (a) confirm what leaves the browser (page address without query, title, screen width, outside referrer origin; the visitor's IP address as with any request); (b) GoatCounter is run by an individual in Ireland with servers in Finland and Germany and is not in the processor list of item 42: is an agreement needed and how should the notice name it? (c) Is a consent notice needed for Israel, the United States and EU visitors? (d) Does the free plan's "reasonable public use" fit a project whose rewards are funded by businesses, and is a paid or self-run copy wanted? (e) The account's own settings in the owner's dashboard were not opened by us: check them.
- Gates: `"enabled": false` in `data/analytics.json`, pull request, merge (no code change).
- Live today: on (`enabled` true, host `bettervolunteer.org`), by the owner's choice with this item open. Runs only on a fixed list of public pages for signed-out visitors.

### Item 61 (L9 invitation emails; `data/waitlist.json` `invite_expires_days` 14, `invite_batch_max` 50, DRAFT)
- Question: (a) Is it enough that the waiting-list consent says "tell me when I can join"? Yes or no. (b) Is 14 days right, and may an expired invitation be renewed without new consent? Yes or no. (c) The email carries no tracking and only a hash of the link's secret is stored: confirm. Yes or no.
- Gates: no switch; staff run Invite next N by hand at `/admin/waitlist/entry/invite-next/`.
- Live today: available to staff; nothing runs on its own.

### Item 62 (L9 where a member lives)
- Question: (a) May an optional city be asked at sign-up under item 40's cookie wording and the privacy notice? Yes or no. (b) May the country, taken from the market chosen or guessed, be stored? Yes or no. (c) Is the "days open near you" email, sent only when the member has not turned that kind off, acceptable without separate consent? Yes or no.
- Gates: no switch; `User.city` and `User.country`, both in "Download my data".
- Live today: live with the Join form.

### Item 9 (crowd image licence)
- Question: the licence of the archived crowd hero image is unknown. The owner chose on 2026-10-19 to show it publicly meanwhile; the plan asks for a legal answer.
- Gates: no switch. If a claim or a refusal arrives, replace the two files `apps/pages/static/pages/img/hero-crowd*.jpg` (`CLAUDE.md`, Brand non-negotiables).
- Live today: shown on the public site.

## Group 8. Hours report and downloads

### Item 13 (C14, C16 waivers and hour downloads; L8b report)
- Question: whether a typed full name and date is a valid acceptance in Israel and the United States; how long an accepted waiver is kept after the volunteer deletes their account; whether a nonprofit may download volunteers' display names with their hours.
- Gates: `BV_HOURS_REPORT=1` (`settings.HOURS_REPORT_OPEN`, `config/settings/base.py:207`) turns on the hours report pages `hours:report` and `hours:report_csv` under `/o/<org>/manage/verify/`. `.github/workflows/deploy.yml` does not pass this variable (it passes only `IMAGE_BUCKET` and `NONPROFIT_OPEN`, and the deploy replaces every environment variable), so turning it on needs a workflow change by pull request first; no ready-made steps are recorded in the NOTES. Off: leave the variable unset.
- Live today: report off. Waivers (typed name and date) are live as built.
- Facts: `apps/hours/NOTES.md` (L8b). The report holds verified entries only, by `worked_on`, at most 366 days; columns Date, Volunteer (display name), Volunteer day, Minutes, Hours and a Total row; owners, admins and coordinators only; no emails, no descriptions; cells beginning with `=`, `+`, `-`, `@`, tab or return are quoted. It reads only and writes nothing.

## Group 9. Data retention and privacy (general)

### Item 5 (privacy; the retention and sharing parts not placed above)
- Question (as listed in the plan): Israel's Amendment 13, US state laws, location data, minors and COPPA, cookies, EU hosting. Specific confirmations: (C2) an invited email address is kept until the invitation is answered, cancelled or the person's account is deleted; (C4) a day's organisers see display names of people signed up, never email addresses; (C6) an hour entry and its audit trail are kept until the volunteer deletes the account, a deleted verifier is blanked, the team sees volunteers' display names and the volunteer sees the verifier's display name and any decline reason: confirm retention, who may see names and whether a self-reported hour is a record we may hold; (C9) a member card shows only the level, with no name, to anyone holding its 10-minute link with no sign-in, and a card number is stored per person until deletion: confirm whether a business must sign in to check a card, the token lifetime and what a business may do with the level.
- Gates: no switch. Retention behaviour is built into the code; changes are code changes.
- Live today: live as built. No minor check exists beyond the 18+ self-confirmation; minors stay out until the owner says otherwise (`docs/HANDOFF.md` open decision 1).
- Facts: `docs/PLAN.md` item 5 (full text); `apps/hours/NOTES.md`; `apps/levels/NOTES.md`; `apps/accounts/NOTES.md`. Related parts sit in items 21, 33, 36, 37, 39, 42, 43, 49 and 62 above.

## Decisions

Fill one row per item. Do not enter a decision here without the written confirmation noted at the top.

| Item | Answer (yes/no) | Date | Decided by |
|------|-----------------|------|------------|
|      |                 |      |            |
|      |                 |      |            |
|      |                 |      |            |
|      |                 |      |            |
|      |                 |      |            |
