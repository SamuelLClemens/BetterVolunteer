# Data sources (slice BVA-13)

Built from `data/data_sources.json` by `uv run python scripts/check_data_sources.py --write`; `scripts/check.py` fails when this file differs. Rule (owner, 2026-12-04): a fact that ships needs at least 3 independent sources that agree, with the links; with fewer it is labelled ESTIMATED with its reason. Three pages that copy one origin count as one, and the guard counts distinct sites.

Every number in a data file still marked DRAFT is one of: an OWNER_SET product choice (a limit, a switch, a target, a wording: it states no outside fact, so there is nothing to source; the owner confirms it), a FACTS row below (an outside fact with its links or its ESTIMATED label), or a PER_ENTRY file (observances: each entry carries its own sources or its own estimated reason).

## Outside facts

| File | Fact | Where it shows | Sources or label |
|---|---|---|---|
| `countries/il/country.json` | Israel's week starts on Sunday and the weekend is Friday and Saturday; Saturday is the weekly rest day of Jewish employees (the law gives others their own day). | Calendar week and weekend filters (Israeli site) | Verified: https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/supplementalData.xml, https://en.wikipedia.org/wiki/Workweek_and_weekend, https://www.legal500.com/intelligence/israel/employment-and-hr/israeli-labour-law-the-essentials, https://chambers.com/practice-guides/guides/employment-2026/israel/law-and-practice (read 2026-12-10) |
| `countries/il/country.json` | Israeli everyday distances are in kilometres. | Distances in Find and near me (Israeli site) | **ESTIMATED**: Pages read show kilometres per hour for speed limits (Globes, Wikipedia Road signs in Israel) but none states route distances; two sites at most. Israel is a metric country, so the risk is low. (read 2026-12-10) |
| `countries/il/country.json` | Israel is one zone, Asia/Jerusalem (UTC+2, daylight time UTC+3). | Time zone of every Israeli day | Verified: https://raw.githubusercontent.com/eggert/tz/main/zone.tab, https://www.timeanddate.com/time/zone/israel, https://en.wikipedia.org/wiki/Time_in_Israel, https://time.is/Jerusalem (read 2026-12-10) |
| `countries/il/holidays.json` | The Gregorian dates of the Israeli days of rest (Pesach days 1 and 7, Independence Day, Shavuot, Rosh Hashanah days 1 and 2, Yom Kippur, Sukkot day 1, Shemini Atzeret) for 2026 to 2030. All 45 dates match every source read. | Find's 'Not on Shabbat or holidays' filter and the Israeli calendar | Verified: https://www.hebcal.com/, https://www.timeanddate.com/holidays/israel/2028, https://www.chabad.org/holidays/default_cdo/year/2028/jewish/holidays-2028.htm, https://bod.org.uk/jewish-festival-dates/ (read 2026-12-10) |
| `countries/il/holidays.json` | The same days for 2031, except Rosh Hashanah day 2 (see next row). All dates match every source read. | Same | Verified: https://www.hebcal.com/, https://www.timeanddate.com/holidays/israel/2031, https://www.calendardate.com/il_year2031_holidays.php (read 2026-12-10) |
| `countries/il/holidays.json` | Rosh Hashanah day 2 of 2031 is 2031-09-19. | Same | **ESTIMATED**: Two sites agree (Hebcal, timeanddate); the third table lists only day 1 (2031-09-18) and the Chabad 2031 page failed. It follows directly from day 1. (read 2026-12-10) |
| `countries/il/holidays.json` | The weekly rest day is Saturday (Shabbat). | Same | Verified: https://en.wikipedia.org/wiki/Israeli_labor_law, https://www.legal500.com/intelligence/israel/employment-and-hr/israeli-labour-law-the-essentials, https://chambers.com/practice-guides/guides/employment-2026/israel/law-and-practice (read 2026-12-10) |
| `countries/il/holidays.json` | Friday candle-lighting is about 15:55 to 16:20 on the shortest days (early December) and about 19:00 to 19:30 from June to early July, by city; the file's 16:00 rest hour is a cautious owner choice inside that range. | The evening before Shabbat counts as rest from this hour | Verified: https://www.hebcal.com/, https://www.newsru.co.il/jtradition/4dec2026/candles.html, https://www.ynetnews.com/jewish-world/article/bkmh3l2j7g (read 2026-12-10) |
| `countries/us/country.json` | The US calendar week starts on Sunday. | Calendar week in Find and the calendar (US site) | Verified: https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/supplementalData.xml, https://en.wikipedia.org/wiki/Week, https://www.timeanddate.com/calendar/days/saturday.html (read 2026-12-10) |
| `countries/us/country.json` | The US weekend is Saturday and Sunday. | Weekend filters (US site) | **ESTIMATED**: Two sites read (Unicode CLDR week data, Wikipedia Workweek and weekend). A BLS release speaks of weekend work on Saturday and Sunday only in passing, and a government page naming the weekend was not reached. (read 2026-12-10) |
| `countries/us/country.json` | US everyday distances are in miles. | Distances in Find and near me (US site) | **ESTIMATED**: Only two sites read (the federal sign manual MUTCD part 2D and Wikipedia, Metrication in the United States), no third page reached. Certain in practice, but the rule needs 3. (read 2026-12-10) |
| `countries/us/country.json` | The seven US zones listed are the standard IANA zones for Eastern, Central, Mountain, Arizona (no daylight saving), Pacific, Alaska and Hawaii. | Time zone pick when a nonprofit posts a day (US) | Verified: https://raw.githubusercontent.com/eggert/tz/main/zone1970.tab, https://en.wikipedia.org/wiki/Time_in_the_United_States, https://www.timeanddate.com/time/zone/usa (read 2026-12-10) |
| `gethelp.json` | The US crisis line is 988 (call or text, free, 24 hours). | Get help search (OFF until the owner switches it on) | Verified: https://988lifeline.org/, https://www.cdc.gov/howrightnow/get-help, https://www.nimh.nih.gov/health/find-help, https://afsp.org/ (read 2026-12-10) |
| `gethelp.json` | The Israeli emotional first aid line (ERAN) is 1201, around the clock. | Get help search (OFF) | **ESTIMATED**: Two sites read in full (ERAN itself, Child Helpline International). A Jerusalem Post article also gave 1201 but its link was not kept, and a hotline directory gave conflicting readings. Confirm before the Get help switch goes ON. Read: https://en.eran.org.il/emotional-first-aid/, https://childhelplineinternational.org/israel-eran-emotional-first-aid-in-israel/ (read 2026-12-10) |
| `national-days.json` | International Volunteer Day is 5 December (UN General Assembly resolution 40/212). | Other opportunities page, Coming up | Verified: https://www.gdrc.org/doyourbit/intl-volunteer-day.html, https://www.gov.za/news/events/commemorative-events/international-volunteers-day, https://en.wikipedia.org/wiki/International_Volunteer_Day (read 2026-12-10) |
| `national-days.json` | GivingTuesday 2026 is 1 December 2026. | Same | Verified: https://www.givingtuesday.org/blog/gt-myths/, https://www.visaverge.com/news/givingtuesday-2026-date-charitable-giving-guide/, https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/ (read 2026-12-10) |
| `national-days.json` | Global Volunteer Month is all of April. | Same | **ESTIMATED**: Two sites read (Points of Light, Independent Sector). Neither states the 2027 dates, only 'every April'. (read 2026-12-10) |
| `national-days.json` | Good Deeds Day 2027 is 11 April 2027 (the worldwide day). | Same, listed for both markets | **ESTIMATED**: One site (good-deeds-day.org). The Israeli site good-deeds-day.org.il gives 16 March 2027 for Israel, one source and no second; the file lists 11 April for the Israeli market too. The date is announced each year and has no published rule. Value not changed: sources do not agree; the owner decides (OWNER DESK). (read 2026-12-10) |
| `national-days.json` | National Public Lands Day 2027 is Saturday 25 September 2027 (fourth Saturday of September). | Same | **ESTIMATED**: Two organisations read (NEEF, National Park Service); a third page was read but not named by the research tool. 25 September 2027 is the fourth Saturday by the calendar. (read 2026-12-10) |
| `nonprofit_door.json` | The weekend used to count working days in Israel is Friday and Saturday (weekday numbers 4 and 5). | Target day a waiting nonprofit is told | Verified: https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/supplementalData.xml, https://en.wikipedia.org/wiki/Workweek_and_weekend, https://www.legal500.com/intelligence/israel/employment-and-hr/israeli-labour-law-the-essentials, https://chambers.com/practice-guides/guides/employment-2026/israel/law-and-practice (read 2026-12-10) |
| `nonprofit_door.json` | The weekend used to count working days in the US is Saturday and Sunday (weekday numbers 5 and 6). | Target day a waiting nonprofit is told | **ESTIMATED**: Same two sites as the US weekend row of countries/us/country.json; no third. (read 2026-12-10) |
| `places.json` | Each US ZIP or city and Israeli city point (rounded to 2 decimals) is where GeoNames puts it. | Near-me search | **ESTIMATED**: One origin (GeoNames, CC BY 4.0). Tens of thousands of points cannot each have 3 sources; spot-checks against the Census gazetteer were not made in this slice. (read 2026-12-10) |
| `quests.json` | Martin Luther King Jr. Day is the third Monday of January, a federal holiday and a national day of service. | Seasonal quest window (US) | Verified: https://www.law.cornell.edu/uscode/text/5/6103, https://www.govinfo.gov/features/MLK-Day-2026, https://blogs.loc.gov/law/2023/01/martin-luther-king-jr-and-his-national-day-of-service/, https://www.hiv.gov/blog/martin-luther-king-jr-national-day-of-service (read 2026-12-10) |
| `quests.json` | The September 11 National Day of Service and Remembrance falls on 11 September. | Seasonal quest window (US) | Verified: https://americorps.gov/911-day, https://www.nps.gov/subjects/npscelebrates/september-11.htm, https://bja.ojp.gov/news/national-day-service-and-remembrance (read 2026-12-10) |
| `quests.json` | GivingTuesday is the Tuesday after Thanksgiving, which is the fourth Thursday of November (the quest rule: fourth Thursday plus 5 days). | Seasonal quest window (US) | Verified: https://www.givingtuesday.org/blog/gt-myths/, https://www.visaverge.com/news/givingtuesday-2026-date-charitable-giving-guide/, https://www.law.cornell.edu/uscode/text/5/6103, https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/ (read 2026-12-10) |
| `quests.json` | The Israeli windows follow the Good Deeds Day date (see national-days.json, ESTIMATED) and the dates of Rosh Hashanah and Pesach (see holidays.json). | Seasonal quest window (Israel) | **ESTIMATED**: The Good Deeds Day window rests on a date that has fewer than 3 sources (see its row for national-days.json); the holiday part is verified in holidays.json. (read 2026-12-10) |

## Per-entry files

| File | Rule |
|---|---|
| `countries/il/observances.json` | Each entry carries its own sources, or an estimated reason (and a Hebrew one for Israel) that the page shows. The guard checks every entry. |
| `countries/us/observances.json` | Each entry carries its own sources, or an estimated reason (and a Hebrew one for Israel) that the page shows. The guard checks every entry. |

## Owner-set numbers (no outside fact)

| File | Why no source applies |
|---|---|
| `about.json` | Holds no numbers: the About and contact switches and slots the owner fills. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `age.json` | The teen switch (OFF) and the youngest age for it are the owner's product choices of 2026-12-08; they state no outside fact. What age a person may join at, and with whose consent, is a legal question for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `analytics.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `app.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `audience.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `badges.json` | Badge tier thresholds: the owner's game design. |
| `belonging.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `benefits.json` | Hold hours, offer days and caps of the benefit engine: the owner's commercial rules. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `bridge.json` | Map point coordinates for the two country rings on the Countries page: drawing positions of the owner's design, not a surveyed fact. |
| `business_offer.json` | Counts at which the business page may show a number: floors the owner sets to avoid showing small numbers. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `business_page.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `checkin.json` | How often a position is read while checked in: the owner's number of 2026-10-30. |
| `company.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `countries/il/market.json` | Languages, host and brand of the Israeli site: the owner's choices. |
| `countries/us/market.json` | Languages, host and brand of the United States site: the owner's choices. |
| `countrysplit.json` | Redirect hold days and bucket names of the Israel instance: operations settings. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `credentials.json` | Credential validity days and levels: the owner's rules. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `crews.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `drafts.json` | Draft page texts and the owner's pending choices: wording and ages are legal questions for counsel, not facts to source. |
| `enrichment.json` | Fetch limits and image sizes for imported nonprofit pages: engineering limits the owner confirms. |
| `explainer.json` | Holds no numbers beyond legal item ids: the explainer switch. |
| `find.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `giving.json` | Pledge limits and donation minimums and maximums (in minor currency units): the owner's rules. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `goals.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `identity.json` | Identity check timeouts and document kinds: the owner's integration choices. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `impact.json` | Cache seconds of the Impact page and its Donate switch; no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `impact_panel.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `jobs.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `languages.json` | Which languages are live: the owner's choice, ruled by the 100 percent and native review rule. |
| `launch.json` | Launch gates (how many days or nonprofits before a tab opens): the owner's rollout choices. |
| `legal.json` | Holds no numbers: empty legal text slots that counsel (Omer Hanegbi or Omri Siri) fills. |
| `levels.json` | The 20 level hour thresholds and fruit names are the owner's game design (8 hours is one volunteering day by the owner's rule); they are not a measured fact. |
| `markets.json` | Which markets exist and how long the choice cookie lasts: the owner's choices. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `measures.json` | Staff targets (show-up, second day, pilot sizes): goals the owner sets, not measurements of the world; the page shows them beside the real counts. |
| `media.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `memories.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `messaging.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `metros.json` | Which cities the product groups as one launch metro: a product grouping the way a person would draw it, not a statistical-area claim; a test checks each city exists in places.json. |
| `nearme.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `notify.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `paper.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `plans.json` | Sponsorship plan sizes and null prices: the owner's commercial terms. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `professional.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `profile_share.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `proposals.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `ratings.json` | Rating counts, flag months and reasons: the owner's rules; the retention months are a legal question for counsel. |
| `registry_lists.json` | Which open lists may be loaded and their switches: the owner's choices; each list's licence is a legal item. |
| `responses.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `revenue.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `rewards.json` | Discount sizes and level benefit rules: the owner's commercial terms. |
| `safety.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `social.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `socials.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `status.json` | Hours, grace months and reminder leads of the status rule: the owner's rule. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `supply.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `talent.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `waitlist.json` | Rate limits and retention days of the waiting list: the owner's rules; retention is a legal question for counsel. |
| `waivers.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. |
| `wallet.json` | Wallet pass names and colour: the owner's design. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
| `whatsapp_invites.json` | Limits, caps, switches and wording the owner chose for this feature; it states no outside fact. Items tied to law are legal questions for counsel (Omer Hanegbi or Omri Siri), not sourced here. |
