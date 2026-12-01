# Incident, 2026-11-26 to 2026-12-01: the database was paused for passing the Neon Free limit, and every deploy failed at the backup step

Times are UTC. Figures are measured unless a line says "inferred" or "not measured".

## What happened
- Neon paused the project "Better Volunteer" (the production database) for passing its monthly Free plan limit: 120.05 CU-hours of compute since 1 Nov, against 100 per project (the console showed that figure for both projects together; its banner names the production project as the one paused). The other two limits were not the cause: network transfer 3.5 GB and storage 0.42 GB. Source: the Neon console usage page, read by the owner on 2026-12-01.
- From 2026-11-26 11:25 every database connection was refused with "Your account or project has exceeded the quota. Upgrade your plan to increase limits." The first such line in the `bv-web` log is 11:25:18; the last is 2026-12-01 00:00:01.
- Last good backup: `bv-backup-n8dx2`, 2026-11-26 10:56, about 30 minutes before the first refusal. No copy was made from then until the database answered again (the nightly workflow and the deploy's `pre-migrate` copy both failed).
- Deploys of `main` failed at "Back up the database before migrating" ("The execution failed") on runs 45835251566, 46012276026, 46149010244, 46268337174 and 46454893345 (the last on 2026-11-30 15:50, head 3d149d8). The migrations queued since 2026-11-25 were never applied, so nothing merged since then reached production.
- Pages that need no database (the home page, static files, `/health`, `smoke.py` 8 of 8) kept working. Sign-in, the register pages, the sitemap and every other database page answered 500 (about 700 to 1,800 a day). The daily jobs failed too.
- The backup guard behaved correctly: it stopped the deploy before the database was touched. Nothing in `deploy.yml` was weakened or needs to be.

## Recovery
- Neon's usage period is the calendar month. At 2026-12-01 00:00 the quota reset and the database answered again: the last "exceeded the quota" line is 00:00:01, and at 00:10 `/sitemap.xml` and a register page returned 200. No upgrade was needed.
- Proof that the deploy path works again is not `smoke.py` (it passed during the whole outage, because it never queries the database). It is all of these together: a succeeded `bv-backup` execution, a new `pre-migrate` object in the backup bucket, a succeeded `bv-migrate` execution, and no "exceeded the quota" line in the `bv-web` log after the deploy.

## Why the compute ran out (traffic measured, compute inferred)
- Requests to `bv-web` rose from about 4,000 to 6,000 a day to about 29,000 to 58,000 a day from 2026-11-17 (Cloud Monitoring `request_count`).
- On 2026-11-24, the last full day before the outage (39,464 requests), 38,057 (96 percent) came from the crawler `meta-externalagent/1.1`. Of the 4,111 requests that need the database, 3,091 were its.
- Neon suspends compute after 5 minutes idle. Replaying that day's log under that rule, the database is awake about 17.9 of 23.3 hours with the crawler (longest idle gap 1 h 23 min) and about 3.9 hours without it (longest gap 1 h 51 min). At the Free plan's smallest size (0.25 CU) that is about 4.5 against 1 CU-hours a day. This conversion is inferred: compute can scale above 0.25 CU.
- The other traffic is not free either. On 2026-11-14, before the rise, none of the 3,982 requests came from the crawler, and the rest alone kept the database awake about 9.2 of 23.7 hours.
- Which paths need the database comes from the outage itself: join, log in, accounts, an organisation's message and hours pages and the home page answered 200 or 302 while every connection was refused. A path not known to be free counts as a database request, so these figures lean towards more database use.
- A sample of 60,000 requests (2026-11-29 and 30, taken during the outage) shows the crawler ignores `robots.txt`: 56,560 requests (94 percent) were its, none fetched `/robots.txt`, and 48,059 of them (85 percent) went to join, log in and sign-up pages that `robots.txt` disallows. The paths match the links on each register page (message, hours, removal, join, log in); that reading is inferred from the paths. The sample says nothing about compute, because those pages did not use the database.
- Not measured: the share of the 120 CU-hours that this crawler caused, and how much of the total belongs to the second project in the console (`better-volunteer-il`). Neon shows totals only.
- Since 2026-11-11 (slice A2, `index_unclaimed`) the 1.25 million register pages are meant to be open to crawlers, so a crawler that never stops finds endless pages.

## The fix (this pull request)
- `apps/core/crawlers.py`: `meta-externalagent` answers 403 on every address except `/robots.txt`, from the second middleware, before any session, language or query (a test asserts zero queries). `facebookexternalhit`, the preview made when someone shares a link on Facebook or WhatsApp, is a different agent and is not touched.
- `robots.txt` names the same agent with `Disallow: /`, for the day it starts to listen.
- Expected effect, inferred from the replay above: the database sleeps for most of the day, so compute falls to about 1 to 2.5 CU-hours a day at 0.25 CU, against 4.5 with the crawler. Read the Neon usage page a week after the deploy and compare.
- Not done, by decision of this slice: the 1.25 million register pages stay open to every other crawler (the A2 setting `index_unclaimed` in `data/enrichment.json`, still marked draft for the founder to confirm).

## What to do if it happens again
1. The deploy stops at "Back up the database before migrating": read the job's log first: `gcloud logging read 'resource.type="cloud_run_job" AND resource.labels.job_name="bv-backup"' --project bettervolunteer-prod-4817 --freshness=1d --limit=20`. "exceeded the quota" means this incident.
2. Open the Neon console, usage page. Read compute against 100 CU-hours and the date the period ends (the first of the month, UTC).
3. Choose: wait for the reset (free), or upgrade to Launch (pay as you go, US$0.106 per CU-hour, see the Neon row of the "Private test website" table in `docs/OPS.md`). The owner decides and clicks it.
4. After the database answers again, run `gh workflow run deploy` (never `gcloud run jobs execute bv-backup` alone), then check the four proofs above.

## Blind spots still open (follow-ups, nothing built here)
- Nothing warns before the limit. On 2026-12-01 `gcloud monitoring policies list` for the project exited 0 and printed no policy, so no Cloud Monitoring alert existed (SR1's policies are written but not applied). Whether Neon emailed the owner a usage notice is unknown. Apply SR1 (`scripts/alerts.py`) and ask Neon for an email at about 70 percent of compute.
- The deploy's smoke test passes while the database is down. A smoke step that reads one database page would have turned this from "backup failed" into "database unreachable" on the first day.
- If the register crawl by other agents also costs too much, the next lever is a cache header on the public register pages, or a rate limit per agent.
