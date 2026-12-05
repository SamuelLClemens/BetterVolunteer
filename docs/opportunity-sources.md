# Sources of dated volunteer opportunities (checked 2026-12-02; US sweep for OF2 on 2026-12-05)

Every source checked for the weekly feed of dated volunteer days (`apps/external/providers.py`), with its terms, its robots.txt, its access and the verdict. Earlier reading of platform terms is in `docs/RESEARCH.md` section 6 and `docs/SEED-RESEARCH-2026-12.md` section 2.4; this file adds the public-data check of 2026-12-02 and does not repeat those rows in full.

## Verdicts

- **PERMITTED**: a public API or open dataset whose robots.txt allows the path we read and whose terms do not forbid reuse. Built, behind its own switch.
- **PARTNER**: usable only by agreement or a key the owner must ask for. Not built; an owner question below.
- **NO**: terms or robots.txt forbid it, the data is stale or undated, it holds personal data, or the volume is negligible. Not built.

## Owner decision

On 2026-12-02 the owner decided that entries from public-data sources go live under legal item 60. The decision covers names, dates, places, links and our own one-line words. It does not cover copied descriptions, so no description from a source is stored or shown. It is an owner decision, not a legal answer; the open questions below go to Omer Hanegbi or Omri Siri.

## United States

| Source | Access | Terms and robots.txt | Volume (measured 2026-12-02) | Verdict |
|---|---|---|---|---|
| National Park Service events API (`developer.nps.gov/api/v1/events`) | key (`NPS_API_KEY`) | no licence or limit stated (legal item 47, SR-7); already live since R1b | 51 days listed live and 172 in the trial (2026-11-10); the key never reaches the refresh job (defect X1) | PERMITTED, built earlier (`nps.py`, `nps_enabled`) |
| NYC Parks "Public Events - Upcoming 14 Days" (NYC Open Data, Socrata `w3wp-dpdi`) | open JSON API, no key | data.cityofnewyork.us robots.txt allows `/resource/`; the NYC Open Data FAQ states no restrictions on the use of Open Data; the nyc.gov terms of use say all rights reserved (conflict, see questions) | about 57 volunteer events in the 14-day window, roughly 100 to 120 a month; only 14 days ahead | PERMITTED, built (`nycparks.py`, `nycparks_enabled`) |
| nycgovparks.org XML feeds (`/xml/`) | XML | robots.txt disallows `/xml/` | same events | NO (robots); the Socrata copy is used instead |
| NYC Service opportunities (Socrata `bquu-z2ht`) | open API | open data | last rows 2018 | NO (stale) |
| NYC volunteer opportunities (Socrata `shpd-5q9m`) | open API | open data | last update 2019, no dates | NO (stale, undated) |
| NYC volunteer directory (Socrata `cjw9-h5zw`) | open API | open data | a directory of organizations with contact people | NO (personal data, not dated) |
| Montgomery County MD volunteer listings (Socrata `rrpb-g5ks`) | open API | open data | stale | NO (stale) |
| Mesa AZ volunteer data (Socrata `bqyi-hmms`) and other Socrata search hits | open API | open data | hours logs or undated roles, not dated days | NO (not dated opportunities) |
| AmeriCorps open data (data.americorps.gov) | open API | open data | grants and members, no dated days | NO (no opportunities) |
| Recreation.gov RIDB | key | federal | facilities and campsites, no volunteer days | NO (no opportunities) |
| volunteer.gov (Department of the Interior) | search page only | robots.txt allows; no API, no feed, no reuse statement found | federal land volunteer roles, many ongoing | PARTNER (ask DOI for a feed) |
| Idealist (VolunteerMatch merged in, 2025) | Listings API by key from support@idealist.org | terms forbid bots and republishing; API by agreement, credit mandatory (RESEARCH.md 6.2) | 80,000 to 100,000 claimed | PARTNER (inquiry, free tier only) |
| Points of Light Engage | partner search API | terms bar automated access without written permission | unknown | PARTNER (ask with Idealist) |
| JustServe | search page; no public API | no reuse grant; its page source exposes a client secret, which was not used or recorded | large, US-wide | PARTNER (ask for a feed) |
| Chicago Park District Activities (City of Chicago Socrata `tn7v-6rnw`) | open JSON API, no key | data.cityofchicago.org robots.txt: crawl-delay 1, `/resource/` not disallowed; the dataset's licence reads "see terms of use" (attribution: Chicago Park District), the terms page was not read | 1 upcoming volunteer event on 2026-12-05 (category "Volunteer Workdays, Night Out in the Parks") | COUNSEL (licence text unread) and negligible volume; not built |
| City Parks Foundation "It's My Park" (NYC, public iCal per month, `cityparksfoundation.org/calendar/month/YYYY-MM/?ical=1`) | iCal, no key | robots.txt names only one crawler group and allows all; no terms page found (`/terms-of-use/` answered 404); a private nonprofit, not a government source | 30 events in the 2026-12 file (dates not filtered) | COUNSEL (no reuse terms) and the same area as NYC Parks; not built |
| North Carolina DNCR events (Localist API `events.dncr.nc.gov/api/2/events`) | open JSON API, no key | robots.txt has no rule on `/api`; no terms found; the host's certificate chain is incomplete, so a verifying client fails | 0 volunteer events on 2026-12-05 (State Parks days are seasonal) | COUNSEL (terms not found); recheck in spring; not built |
| Boston city events RSS (`boston.gov/rss/events`) | RSS | robots.txt allows | 25 dated items, none about volunteering | NO (not volunteer days) |
| Hawaii DLNR State Parks volunteer calendar (iCal) | iCal | answers a bot challenge (403) | unknown | NO (bot challenge, not bypassed) |
| Austin, Los Angeles city event datasets | open API | open data | convention centre and council calendars, no volunteer days | NO (no volunteer days) |
| Chicago Park District website, Portland, Seattle, Three Rivers Parks | HTML pages | no feed or API found | not read | NO (no feed) |
| Philadelphia, Denver, Texas, Washington State Parks | no feed found (404) | not read | unknown | NO (no feed) |
| Michigan DNR, USFWS, US Army Corps, Colorado Parks and Wildlife, US Forest Service, California State Parks, SF Rec and Park, LA Parks, Oregon State Parks | websites | refused automated access (403 or a challenge) or the connection failed on 2026-12-05 | unknown | NO (refused or unreachable; not verified) |
| BLM events | HTML page | not read | no feed found | NO (no feed) |
| About 30 city, county and state Socrata domains (catalogue search "volunteer", "events calendar") | open API | open data | only historical, survey or hours-log datasets (for example Oakland 2015, Pierce County hours) | NO (stale or not dated days) |
| American Red Cross | search page | robots.txt and terms bar automated access | blood drives and roles | NO (robots and terms) |
| Feeding America and food banks | each food bank's own site | fragmented; only one bank (GCFB) has a Tribe REST endpoint | negligible per source | NO (fragmented, negligible) |
| Habitat for Humanity | search page | terms reserve copying | builds by affiliate | NO (terms) |
| serve.gov, mlkday.gov, 9/11 Day | search or campaign pages | no feed or API found | one or two national days | NO (no feed); the national days are already linked through R1a |

## Israel

| Source | Access | Terms and robots.txt | Volume | Verdict |
|---|---|---|---|---|
| data.gov.il | CKAN API | robots.txt `Disallow: /api/`; the volunteering datasets are coordinator contact lists or unrelated | no dated volunteer days | NO (robots, personal data) |
| ivolunteer.org.il (the Israeli Volunteering Council) | blog RSS only | no event feed | articles, not days | NO (no dated days) |
| goodds.org | website | an unrelated site; Good Deeds Day is run by Ruach Tova | none | NO (unrelated) |
| Ruach Tova and Good Deeds Day | search page | terms forbid robots and reuse without written approval (RESEARCH.md 6.3) | Israel's largest nonprofit database; Good Deeds Day 2027-04-11 | PARTNER (ask for a feed and the Good Deeds Day list) |
| Magen David Adom blood drives | website | a bot challenge; not bypassed | daily blood stations | PARTNER (ask for the station schedule) |
| Leket Israel | website, news RSS | terms bar reuse | field days | NO for scraping; PARTNER for a field schedule |
| oneday (עמותת יום אחד תיקון עולם), oneday.org.il | website; a WordPress REST list of its own days (`/wp-json/wp/v2/volunteering-events`) | robots.txt allows all (`Disallow:` empty); the terms of use (oneday.org.il/terms-of-use, October 2025) sections 2.2, 2.3 and 3.2 forbid copying, distributing or using site content without prior written approval | 4 dated days ever (1 September to 21 October 2026, possibly sample entries), 0 upcoming on 2026-12-02; it runs its own group days for young people and families, not a directory | PARTNER (ask for written approval; email 8 in "Partner request emails"; contact address in section 9 of its terms) |
| Partner slot (OF3, `partner_il_enabled`, `apps/external/partnerfeed.py`) | a feed the partner publishes in our JSON shape (`docs/partner-feed.md`) at an address its written agreement names | no source is named; the address is empty in `data/external_feeds.json` | none until an agreement exists | PARTNER (never runs; becomes PERMITTED only in a pull request that cites the partner's written approval) |
| Tel Aviv-Yafo open data | open data portal | open | no event dataset | NO (no dataset) |
| Jerusalem municipality | website | answered 403 | unknown | NO (refused) |
| gov.il | website | terms reserve copying | no volunteer calendar | NO |
| Latet, Pitchon Lev, KKL-JNF | websites | no feed or API; terms reserve content | roles and campaigns | NO (no feed) |
| Tel Aviv-Yafo and Haifa municipal volunteer centres, Ezrat Achim, Meah Achuz | not checked | not checked | unknown | not checked |

**Israel result:** no source is both permitted and dated, so the Israeli site shows 0 entries from public sources. The days in Israel come from nonprofits posting on Better Volunteer (L8a) and from organizations' own calendar addresses (R1b).

## What the build keeps (both PERMITTED sources)

- Stored: title, start and end, time zone, place, borough or city, the organizer's name, the link to the source's own page, and our own one line ("A volunteer day with NYC Parks in Bronx.").
- Never requested or stored: the source's description, contact names, emails, phone numbers, registration forms or images. NYC Parks is asked only for the columns in `nycparks.COLUMNS`; `matching.scrub` removes emails and phone numbers from every text field as a second line.
- Each card says "From <source>", links out, and offers Log hours, which stay unverified until the organization confirms them.
- An organizer is linked to its page here only on an exact folded name match with one approved nonprofit in the same country (`matching.directory`).
- Each source is read once a week (`provider_refresh_hours`, 156) by the daily job `bv-refresh-feeds`; a failed read retries the next day; a day stops showing when it ends.

## Questions

For Omer Hanegbi or Omri Siri (legal):

1. NYC Open Data: the FAQ says there are no restrictions on the use of Open Data, while the nyc.gov terms of use say all rights are reserved. Which governs the NYC Parks events dataset as we use it (names, dates, places, links)?
2. NPS (legal item 47, SR-7): does listing park event names, dates and links need a written reply from NPS?

For the owner (partner inquiries, free tier only):

3. Idealist Listings API (support@idealist.org).
4. JustServe and Points of Light Engage feeds.
5. volunteer.gov (Department of the Interior) feed.
6. Ruach Tova: a feed of dated days and the Good Deeds Day project list.
7. Magen David Adom: the blood station schedule.
8. Leket Israel: the field day schedule.
9. Defect X1: put the NPS key into the `bv-refresh-feeds` job (owner action, `docs/OPS.md`).
10. oneday: written approval to list its open days (title, date, time, city, link), under sections 2.2 and 3.2 of its terms. Owner decision: send now, or wait until it lists upcoming days (recommended).
11. Chicago Park District dataset `tn7v-6rnw`: does the licence "see terms of use" allow names, dates, places and links? (Volume is one event, so low priority.)
12. City Parks Foundation (NYC) public iCal: no terms found; may the weekly stewardship days be listed with a link back? (Ask the foundation; overlaps NYC Parks.)
13. North Carolina DNCR Localist feed: terms not found; recheck volume in spring, and ask for the certificate chain to be completed.

## Job openings (JB2 sweep of 2026-12-05)

Sources of jobs related to volunteering and nonprofits, for the jobs section (`apps/jobs`). Each finding rests on one reading by one agent, not three sources: re-read before relying on a row. No source is built; the jobs section keeps its own postings by approved nonprofits.

| Source | Access | Terms and robots.txt | Fit | Verdict |
|---|---|---|---|---|
| USAJOBS Search API (`data.usajobs.gov/api/Search`) | key by request (who may apply and the cost not stated on the pages read) | developer terms: public data may be copied and redistributed, "Prior OPM approval is not required"; but `data.usajobs.gov/robots.txt` reads `Disallow: /` | federal agency jobs only, no nonprofit employers, no volunteer filter (keyword only); count not verifiable without a key | COUNSEL (robots against terms) and a weak fit; not built |
| NYC Jobs (Socrata `kpav-sd4t`) | open JSON API, no key | robots allows `/resource/` (crawl-delay 1); the NYC terms text could not be read; no licence field set; attribution DCAS | New York City agencies only; about 299 rows mention community or volunteer; never a nonprofit | COUNSEL (terms unread) and a weak fit; not built |
| Be'er Sheva municipal jobs (data.gov.il `jobs-br7`) | CKAN dataset, licence "Other (Open)" | `data.gov.il/robots.txt` reads `Disallow: /api/`; download not readable | one municipality, not a nonprofit | COUNSEL (robots) and a weak fit; not built |
| NYC Workforce1 job listing (Socrata `ay9k-vznm`) | open API | open data | last updated 2020 | NO (stale) |
| AmeriCorps open data (`data.americorps.gov`), ServiceYear | Socrata; ServiceYear has no documented feed | open data | research, awards and survey datasets, no open positions | NO (no postings feed) |
| Idealist jobs | no public API; API only by separate agreement | terms refer to that agreement | the real match, by partnership only | PARTNER (same inquiry as the Listings API, item 3 above) |
| Peace Corps, Indeed, LinkedIn, NonprofitJobs.org, AllJobs, Drushim, Israel Employment Service | no official feed or API found, or terms and robots bar automated use | various | | NO |

Questions for Omer Hanegbi or Omri Siri (legal): 14. USAJOBS: does `Disallow: /` on the API host bear on use of a keyed API that its terms invite for job boards? 15. NYC Open Data terms text (attribution and reuse; needs a browser, nyc.gov refuses automated readers). For the owner: 16. Whether government jobs belong in a volunteer and nonprofit product at all; neither feed holds nonprofit employers.
