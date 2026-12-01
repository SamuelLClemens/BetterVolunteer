# Seed research: volunteer opportunities and community-minded businesses (2026-12-01)

Status: DRAFT research. Nothing was imported into `data/`, no organization was contacted, and no private individual's data was collected. Written for the owner; legal questions are listed in section 4 and are not answered here. The first run of the web reading was done by two read-only research agents; the main session re-opened ten of the addresses by `curl` on 2026-12-01 (section 2.4).

## 0. Summary

- No code path creates a volunteer day (`Event`) or an offer (`Offer`) from outside data. The only outside path is the "Listed from" feed, which stores third-party days as `ExternalDay` rows that are shown but not created as days. No public source holds the fields a business offer needs (units, value, terms, last day of use, per-member limit). Only the business can supply them. Business partners can therefore be seeded only by outreach.
- Opportunities: every terms page that stated a reuse rule (rows marked "bars copying" or similar in section 2) forbids copying or commercial reuse without written consent, and no terms page read granted a reuse licence; for many rows no terms were read (marked unknown). `docs/RESEARCH.md` section 6.1 reached the same conclusion from 13 terms pages (platforms and public bodies; some overlap with the hosts below): 12 reserve copying and republishing without written permission. The recommended route is the organization's own posting or its own calendar feed after a claim, plus the National Park Service feed.
- The one measured lever for supply today is the National Park Service feed: 51 "Listed from" days live on `/en/calendar/` against 172 days in 23 parks found in the trial (`docs/MASTER-PLAN.md` section on supply, 2026-11-10 counts), and defect X1 (the key never reaches `bv-refresh-feeds`). Israel has 0 listed days and no free source.
- Candidate list: 30 United States organizations and 29 Israeli organizations (20 and 19 volunteer hosts, 10 businesses each). By rating, the United States rows are 7 H, 20 M and 3 L, and the Israeli rows are 10 H, 10 M and 9 L. Only 13 of the 20 United States hosts and 2 of the 19 Israeli hosts publish a dated or recurring in-person schedule on their own site.
- Two public business lists were read and not used: the B Lab directory and the Maala ranking both bar robots and copying and need written approval for commercial use.

## 1. The exact data shape needed

Source: the models and data files of the repository at `origin/main` (commit `4a88172d`). There is no `data/*.json` file for opportunities or partners: the files in `data/` hold switches, limits and wording (for example `rewards.json`, `business_offer.json`, `benefits.json`, `external_feeds.json`). The management commands that exist (`load_registry`, `enrich_orgs`, `metro_shortlist`, `invite_nonprofits`, `invite_supply`, `refresh_external_feeds`, `notify_openings`) load registers, fetch feeds or send invitations; none creates days or offers; only `refresh_external_feeds` writes third-party days, as `ExternalDay` rows. The sandbox seeds (`apps/sandbox/seeds/`, for example `s62_wall.py`) hold made-up data only and must never hold a real organization.

### 1.1 A volunteer opportunity ("day"): `apps/events/models.py` `Event`

| Field | Required | Notes |
|---|---|---|
| `org` | yes | An approved nonprofit `Organization`. A day cannot exist without an organization that has been created and approved. |
| `title` | yes | Up to 120 characters. |
| `description` | no | Up to 2,000 characters. |
| `starts_at`, `ends_at`, `timezone` | yes | Exact dates and times; an IANA zone from the list in the model. An ongoing role (`ongoing`) uses the posting time and the date it stops being offered. |
| `venue_name`, `address`, `city`, `country` | yes (city optional) | `country` is `IL` or `US` in this research. |
| `latitude`, `longitude`, `radius_m` | yes | The venue pin and the check-in circle (25 to 1,000 metres, default 150). A remote day uses 0, 0. Coordinates can be derived from `data/places.json` (GeoNames) only for a city or ZIP, not for a street address. |
| `need`, `capacity`, `remote`, `private_site`, `schedule`, `good_for`, `spoken` | no | Calendar filters and role details. |
| `causes` (`EventCause`), `roles` (`Role`, with ages, screening, languages, skills) | no | Cause slugs from `apps/events/data/causes.json`. |

The feed shape for "Listed from" days (`apps/external/models.py`) is smaller: `ExternalSource` (organization, URL, market) and `ExternalDay` (`external_id`, `title`, up to 300 characters of `summary`, `place`, `starts_at`, `ends_at`, `timezone`, `all_day`, `local_date`, `original_url`). No organizer name, email, phone or image is stored (legal item 49).

### 1.2 A business partner: `apps/orgs/models.py` `Organization`, `apps/rewards/models.py` `Pledge`, `apps/benefits/models.py` `Offer`

| Record | Fields | Who can supply them |
|---|---|---|
| `Organization` (kind `business`) | name (120), summary (160), description (2,000), country, city, website, status (`pending` until staff approve), logo, banner | Public facts (name, website, city) can be researched. Logo and banner need the business's permission (legal items 66, 158). An owner `Membership` (a person who signs in) must exist. |
| `Pledge` (the base 5% discount, `data/rewards.json` `base.discount`) | category (a slug of `apps/rewards/data/perks.json`: food, grocery, clothing, school, health, services, culture, other), shop address, latitude, longitude, `discount_percent`, `accepted_by` (a user), `accepted_at` | Only the business: a person at the business must accept the pledge. |
| `Offer` (benefit pool; built, OFF, items 154 to 158) | kind (discount, item, service, room night, flight, sponsored day, gift card), title (120), terms (2,000, printed with each unit), units, value per unit, currency, metro, minimum level, categories, `starts_at`, `ends_at`, `use_by`, per-member limit, state (`draft` to `approved`; staff approve before release) | Only the business. No public source holds units, value, terms or dates. |

### 1.3 What follows from the shape

- A real day needs an approved nonprofit first (claim, then staff review, `BV_NONPROFIT_OPEN` OFF) and an exact start, end, address and pin. Public pages in this research mostly give none of these (section 2).
- A real offer needs a person at the business to accept the pledge and write the terms. Seeding offers by staff typing would invent the business's promise and is not offered as an option.

## 2. Candidate lists

### 2.1 Reading the lists

- Split fixed here: at most 30 per instance, as 20 volunteer hosts (A) and 10 businesses (B). The Israeli list has 19 hosts because the twentieth host had no official address that could be confirmed (Yad LaKashish, dropped).
- Cities follow `docs/OUTREACH.md`: New York City, Philadelphia and Boston; Jerusalem and Tel Aviv-Yafo. National organizations appear only where they run days in those cities. Greyston Bakery (Yonkers) and Equal Exchange (West Bridgewater) are outside the three cities and are marked.
- Only incorporated organizations appear. No sole proprietor, no person, no contact address and no telephone number was recorded.
- "Opened" means a fetch on 2026-12-01 by the research agent. The fetch tool returned a summary written by a small model, so every terms paraphrase is second-hand; treat the paraphrases as pointers to the page, not as its text. "Search summary" means the item was seen only in a search result. "Unreachable" means the fetch failed (403, refused, DNS), including bot protection.
- Confidence scale (applies to the page and its terms, not to the organization's willingness): **H** the site was opened, the volunteer or giving page was confirmed and its terms or copyright page was read; **M** the site was opened but no terms were read, or the volunteer page was not confirmed; **L** search summary only, or unreachable.
- Overlap: "Named in OUTREACH" marks an organization whose name appears in the text of `docs/OUTREACH.md`. The contact sheet itself (`BV-outreach/BetterVolunteer-outreach.xlsx`) was not opened, so overlap with its 175 rows is partly unknown.
- Terms column: "bars copying" means the page says copying, republishing or commercial use needs the owner's written consent. "Scraping" is mentioned only where the page names it.

### 2.2 United States instance (30 rows)

**A. Volunteer hosts (20).** Dated or recurring = a schedule on the organization's own pages (yes, no, unknown).

| # | Organization | City | Volunteer page | Opened | Terms read (paraphrase) | Dated or recurring | Conf. |
|---|---|---|---|---|---|---|---|
| 1 | Food Bank For New York City | NYC | [volunteer](https://www.foodbanknyc.org/volunteer), [calendar](https://volunteer.foodbanknyc.org/calendar) | verified | [privacy and terms](https://www.foodbanknyc.org/privacy/): not-for-profit personal use with credit; commercial use, republication and robots barred without permission | yes (market 2nd and 4th Tuesday; weekday and Saturday shifts) | H |
| 2 | Philadelphia Parks & Recreation (Love Your Park) | Philadelphia | [volunteer](https://www.phila.gov/departments/philadelphia-parks-recreation/get-involved/business-and-individual-volunteer-opportunities) | verified (the Love Your Park host failed a certificate check) | [city terms](https://www.phila.gov/terms-of-use): republishing needs written permission; commercial use barred | yes (Second Saturdays) | H |
| 3 | Esplanade Association | Boston | [volunteer](https://www.esplanade.org/volunteer) | verified | [copyright](https://esplanade.org/copyright/): bars copying beyond personal use | yes (annual and Veterans Day events) | H |
| 4 | Billion Oyster Project | NYC | [volunteer](https://www.billionoysterproject.org/volunteer) | verified (re-checked: 200) | [terms](https://billionoysterproject.org/legal/terms): reproduction needs permission; no competing dataset; disruptive scraping barred | yes (new dates on the 15th monthly) | H |
| 5 | CHiPS | Brooklyn | [volunteer](https://chipsonline.org/volunteer) | verified | not read: unknown | yes (weekly shifts) | M |
| 6 | City Harvest | NYC | [volunteer](https://www.cityharvest.org/volunteer/) | verified | [privacy](https://www.cityharvest.org/privacy/): no reuse terms; terms unknown | unknown (dates on an external portal) | M |
| 7 | New York Cares (named in OUTREACH) | NYC | [volunteers](https://www.newyorkcares.org/volunteers) | home page only | [privacy statement](https://www.newyorkcares.org/privacy-statement): no text or logo copied without permission | unknown | M |
| 8 | Central Park Conservancy | NYC | [volunteer](https://www.centralparknyc.org/volunteer) | verified | not read: unknown | yes (Saturday days) | M |
| 9 | Gowanus Canal Conservancy | Brooklyn | [volunteer](https://www.gowanuscanalconservancy.org/volunteer) | verified | not read: unknown | yes (seasonal shifts) | M |
| 10 | Habitat for Humanity NYC and Westchester | NYC | [volunteer](https://habitatnycwc.org/volunteer/) | verified | not read: unknown | unknown | M |
| 11 | Philabundance (named in OUTREACH) | Philadelphia | [volunteer](https://www.philabundance.org/volunteer-opportunities/) | verified | [terms](https://www.philabundance.org/terms-and-conditions/): covers text messaging only; reuse terms unknown | yes (weekly shifts, by portal) | M |
| 12 | Habitat for Humanity Philadelphia | Philadelphia | [volunteer](https://www.habitatphiladelphia.org/volunteer/) | verified | not read: unknown | unknown | M |
| 13 | Schuylkill River Development Corporation | Philadelphia | [volunteer](https://www.schuylkillbanks.org/volunteer) | verified | not read: unknown | yes (trail maintenance) | M |
| 14 | The Greater Boston Food Bank | Boston | [volunteer](https://www.gbfb.org/volunteer/) | verified | [privacy](https://www.gbfb.org/privacy-policy/): no reuse clause; terms unknown | yes (weekday and Saturday shifts) | M |
| 15 | Boston Cares (named in OUTREACH) | Boston | [calendar](https://www.bostoncares.org/calendar) | home page only | not read: unknown | unknown | M |
| 16 | Habitat for Humanity Greater Boston | Boston | [volunteer](https://www.habitatboston.org/volunteer) | verified | not read: unknown | yes (ReStore; build dates on subpages) | M |
| 17 | Boston Harbor Now | Boston | [volunteer](https://www.bostonharbornow.org/volunteer) | verified (re-checked: 200) | not read: unknown | yes (monthly clean-ups) | M |
| 18 | Project Bread | Boston | [volunteer](https://www.projectbread.org/volunteer) | verified | not read: unknown | yes (one dated event, now past) | M |
| 19 | Community Servings | Boston | [volunteer](https://www.servings.org/volunteer) | verified | not read: unknown | unknown (calendar empty) | M |
| 20 | Rosie's Place | Boston | [volunteer](https://www.rosiesplace.org/volunteer) | verified | not read: unknown | no | M |

Tally: dated or recurring yes 13, unknown 6, no 1. Not opened (blocked): Prospect Park Alliance, NYC Parks, God's Love We Deliver, Trees New York, Cradles to Crayons, Charles River Conservancy, Repair the World (named in OUTREACH), Fairmount Park Conservancy; they are not rated.

**B. Community-minded businesses (10).** None was taken from the B Lab directory (section 2.4). B Corporation status is claimed for none.

| # | Business | City | Evidence page | Opened | Terms read (paraphrase) | Conf. |
|---|---|---|---|---|---|---|
| 1 | Weavers Way Co-op | Philadelphia | [community](https://weaversway.coop/co-op/community/), [calendar](https://weaversway.coop/co-op/calendar/) | verified | not read: unknown | M |
| 2 | honeygrow | Philadelphia area; NYC and Boston unconfirmed | [fundraisers](https://www.honeygrow.com/fundraisers/) (re-checked: 200) | verified | [terms](https://www.honeygrow.com/TOS): personal non-commercial use; copying and scraping barred | H |
| 3 | Saxbys Coffee | Philadelphia | [social impact](https://saxbyscoffee.com/social-impact) (figures from 2018; later B Corp status unclear) | verified | [privacy](https://www.saxbyscoffee.com/privacypolicy): no reuse terms | M |
| 4 | Brooklyn Brewery | NYC | [sustainability](https://brooklynbrewery.com/sustainability) (donations; no volunteer programme stated) | verified | [terms](https://brooklynbrewery.com/terms-and-conditions/): personal use; robots and scrapers barred | H |
| 5 | Flour Bakery + Cafe | Boston | [community](https://www.flourbakery.com/community) | verified | not read: unknown | M |
| 6 | Greyston Bakery (outside the three cities: Yonkers) | NYC metro | [Greyston](https://www.greyston.org) | verified | [terms](https://www.greyston.org/tos): limited viewing licence; extraction and commercial use barred | H |
| 7 | Equal Exchange (outside the three cities; Boston presence unconfirmed) | Massachusetts | [congregations](https://shop.equalexchange.coop/pages/congregations) (weak evidence) | verified | not read: unknown | M |
| 8 | Warby Parker | NYC | [impact](https://www.warbyparker.com/impact) | search summary | not read: unknown | L |
| 9 | Eastern Bank | Boston | [volunteer hours](https://www.easternbank.com/node/11386) | search summary | not read: unknown | L |
| 10 | Boloco | Boston | [page](https://boloco.com/?p=3294) (a workforce partnership, not volunteering) | search summary | not read: unknown | L |

Rating tally for the 30 United States rows: H 7 (rows A1 to A4, B2, B4, B6), M 20, L 3.

### 2.3 Israel instance (29 rows)

**A. Volunteer hosts (19).**

| # | Organization | City | Volunteer page | Opened | Terms read (paraphrase) | Dated or recurring | Conf. |
|---|---|---|---|---|---|---|---|
| 1 | OneDay Social Volunteering, וואן דיי (named in OUTREACH) | national; the city filter listed neither Tel Aviv nor Jerusalem | [events](https://oneday.org.il/young-volunteering-events/) | verified; the event search returned no events and a banner said the site was being rebuilt | [terms](https://oneday.org.il/terms-of-use/): copying or commercial use needs written approval; scraping not named (the research agent's summary; see 2.4) | no (empty on opening) | H |
| 2 | Leket Israel, לקט ישראל (named in OUTREACH) | central Israel | [volunteer](https://www.leket.org/en/volunteer-en/) (re-checked: 200) | verified | [terms](https://www.leket.org/en/terms-of-service/): personal use only; automatic collection needs consent | yes (Sunday to Thursday shifts, advance booking) | H |
| 3 | Latet, לתת (named in OUTREACH) | national; office in Tel Aviv | [volunteer](https://www.latet.org.il/volunteer/) | verified | [terms](https://www.latet.org.il/privacy-policy/) (the footer calls it Terms of Use): copying barred; bots and crawlers barred | no | H |
| 4 | HaShomer HaChadash, השומר החדש (named in OUTREACH) | national | [agricultural volunteering](https://www.hashomer.org.il/agricultural-volunteering/) | verified | [terms](https://www.hashomer.org.il/%d7%aa%d7%a7%d7%a0%d7%95%d7%9f-%d7%95%d7%aa%d7%a0%d7%90%d7%99-%d7%a9%d7%99%d7%9e%d7%95%d7%a9/): republishing needs prior approval | no (self-scheduling portal) | H |
| 5 | Tel Aviv-Yafo Municipality Volunteer Unit | Tel Aviv-Yafo | [volunteering](https://www.tel-aviv.gov.il/Residents/CommunityAndSports/Pages/Volunteering.aspx) | verified | [terms](https://www.tel-aviv.gov.il/About/Pages/TermsofService.aspx): copying, databases, scraping and crawling barred without written consent | no dates (one fixed food distribution mentioned) | H |
| 6 | KKL-JNF, קרן קיימת לישראל | national; Jerusalem archive work | [short-term volunteers](https://www.kkl-jnf.org/volunteers_short_term/) (re-checked: 200) | verified | [terms](https://www.kkl-jnf.org/terms-of-use/): fair use with credit; republishing and commercial use need permission | yes (Sunday to Thursday, at most 12 days a year) | H |
| 7 | Israel Cancer Association, האגודה למלחמה בסרטן | national, about 70 branches | [volunteers](https://www.cancer.org.il/volunteers/) | verified | [terms](https://www.cancer.org.il/terms/): copying and public display need written consent | no | H |
| 8 | Society for the Protection of Nature, החברה להגנת הטבע | Tel Aviv | site opened; volunteer page not confirmed | site verified | [terms](https://www.teva.org.il/terms-of-service): private use; automated extraction barred | unknown | M |
| 9 | Jaffa Institute, מכון יפו | Tel Aviv-Yafo | [get involved](https://www.jaffainstitute.org/get-involved) | verified | not read: unknown | no | M |
| 10 | Pitchon Lev, פתחון לב | Rishon LeZion base | [volunteer](https://www.pitchonlev.org.il/) | verified | not read: unknown | no | M |
| 11 | Let the Animals Live, תנו לחיות לחיות | Ramat Gan | [volunteer](https://www.letlive.org.il/?page_id=68) | verified | not read: unknown | no | M |
| 12 | Yad Ezra V'Shulamit, יד עזרא ושולמית | Jerusalem | none seen | site opened | [terms](https://yadezra.org.il/%d7%aa%d7%a7%d7%a0%d7%95%d7%9f/): copying and republishing need written approval | unknown | M |
| 13 | Elem, אלם | national | [volunteering](https://elem.org.il/volunteering/) | verified | not read: unknown | yes, but remote shifts, not in-person | M |
| 14 | Yedidim, ידידים | national | none seen | site opened | not read: unknown | unknown | M |
| 15 | Pantry Packers (the incorporated entity in Israel is unverified) | Jerusalem | [bookings](https://give.pantrypackers.org/bookings) | site verified; page content unreadable | not read: unknown | unknown (bookable visits) | M |
| 16 | Jerusalem Municipality volunteering | Jerusalem | [volunteering](https://www.jerusalem.muni.il/he/residents/volunteering/) | unreachable (403) | not read: unknown | unknown | L |
| 17 | Meir Panim, מאיר פנים | Jerusalem | [volunteering](https://charity.meirpanim.org/volunteering/) | unreachable (403) | not read: unknown | unknown | L |
| 18 | Yad Sarah, יד שרה | Jerusalem | none seen | unreachable | not read: unknown | unknown | L |
| 19 | United Hatzalah, Ten Kavod programme | 33 cities including both | [programme](https://israelrescue.org/en_CA/programs/ten-kavod/) | unreachable; search summary | not read: unknown (the Israeli entity is unverified) | unknown | L |

Tally: dated or recurring in-person yes 2 (rows 2 and 6), remote only 1 (row 13). Dropped: Yad LaKashish (no official address confirmed), the Jerusalem Foundation (no volunteer page seen), Ezer Mizion and the Jerusalem Botanical Gardens (unreachable).

**B. Community-minded businesses (10).** None was taken from the Maala ranking.

| # | Business | City | Evidence page | Opened | Terms read (paraphrase) | Conf. |
|---|---|---|---|---|---|---|
| 1 | Shufersal, שופרסל | national chain; store presence in the two cities not verified | [community](https://www.shufersal.co.il/corp/community) | verified | [terms](https://www.shufersal.co.il/corp/תנאי-שימוש-אתר-שופרסל): copying, crawlers and scrapers barred | H |
| 2 | Strauss Group, קבוצת שטראוס | national | [community](https://www.strauss-group.com/sustainability/sustainability-report/engaging-stakeholders/supporting-our-community) (figures from 2013) | verified | [terms](https://www.strauss-group.com/about-us/terms-of-use-2/): reproduction, bots and databases barred | H |
| 3 | Dan Hotels, מלונות דן | Jerusalem and Tel Aviv | [social](https://danhotels.com/AboutDanhotels/Social) | verified | [terms](https://www.danhotels.com/AboutDanhotels/LegalTerms): personal use; reproduction needs written consent | H |
| 4 | Dizengoff Center Management, דיזנגוף סנטר | Tel Aviv | [sustainability](https://en.dizengof-center.co.il/sustainability-vision) (hosts nonprofit events; no giving programme seen) | verified | [terms](https://en.dizengof-center.co.il/terms): covers uploaded content only | M |
| 5 | BIG Shopping Centers, ביג | not verified | [social involvement](https://www.bigcenters.co.il/language/en/social-involvement/) (a monthly quiet-centre day; not giving or volunteering) | verified | not read: unknown | M |
| 6 | Azrieli Group, קבוצת עזריאלי | Tel Aviv | [A2Z community](https://azrieligroup.com/?p=7238) | unreachable; search summary | not read: unknown | L |
| 7 | Partner Communications, פרטנר | not verified | [ESG report 2022](https://www.partner.co.il/globalassets/global/esg_report_2022.pdf) | opened, text not extractable | not read: unknown | L |
| 8 | Aroma Espresso Bar, ארומה | Jerusalem origin; nationwide | press only | site unreachable | not read: unknown | L |
| 9 | Rami Levy, רמי לוי | national chain | press only | site opened, links unreadable | not read: unknown | L |
| 10 | Osem-Nestlé, אסם נסטלה | national | [Latet partners](https://www.latet.org.il/en/partners/) (a logo list on another organization's page) | site unreachable | not read: unknown | L |

Rating tally for the 29 Israeli rows: H 10 (rows A1 to A7, B1 to B3), M 10, L 9. Eight of the ten businesses are national chains, so a local partner network in Jerusalem or Tel Aviv-Yafo is not shown by this list.

Insurance and age rules seen on host pages (only where seen, not verified further): Leket uses a National Insurance form and its "on the move" days are for ages 14 and over with an adult; the Tel Aviv-Yafo unit says all volunteers are insured and its volunteers are aged 18 to 40; HaShomer HaChadash ties self-scheduling to insurance verification; Elem's detection role requires age 24 and over.

### 2.4 Public datasets and lists, and the terms read

| Source | Holds | Terms read | Personal data | Reuse |
|---|---|---|---|---|
| [NYC Service volunteer opportunities (historical)](https://catalog.data.gov/dataset/nyc-service-volunteer-opportunities-historical) (re-checked: 200) and a second NYC volunteer dataset | events by category, host and location; last updated 2024-01-25 | no licence on the catalogue page; the [nyc.gov terms](https://www.nyc.gov/home/terms-of-use.page) reserve City content | not stated | unclear; stale; ask NYC Open Data (item 50) |
| [National Park Service data API](https://www.nps.gov/subjects/developer/index.htm) | park events, alerts; refreshed every 2 hours | neither page read states a licence or limits | not stated | already in use (items 47, X1); terms unclear |
| [volunteer.gov](https://www.volunteer.gov) | federal-land volunteer roles (per search summaries) | page failed to render; terms unknown | unknown | unclear |
| [B Lab directory](https://www.bcorporation.net/en-us/terms-of-use/) | certified companies | personal non-commercial use; no robots, copying or republishing; no commercial use (the page answered 403 to `curl` on re-check, so the wording rests on the agent's reading) | company profiles | no |
| [Maala ranking](https://maala.org.il/ranking/), [terms](https://maala.org.il/terms-of-use/) (re-checked: 200) | an ESG ranking; 12 companies visible, all financial | no automated access; copying or commercial use needs written approval | none seen | no |
| [OpenDataPhilly](https://opendataphilly.org/about) | catalogue; no volunteer dataset found | each dataset's own terms apply | unknown | unclear |
| [Tel Aviv-Yafo volunteering page](https://www.tel-aviv.gov.il/Residents/CommunityAndSports/Pages/Volunteering.aspx) and the [Latet partners page](https://www.latet.org.il/en/partners/) | volunteer categories; a corporate logo list | site terms bar copying, databases and scraping | no | no |

Already settled in `docs/RESEARCH.md` and not repeated: Idealist, Points of Light, JustServe, Craigslist, SignUpGenius, Red Cross, Ruach Tova and the data.gov.il licence; the data.gov.il volunteering-coordinators dataset names people and is excluded.

Re-check by the main session on 2026-12-01 (`curl` with a browser user agent, final status after redirects): 8 of 10 answered 200 (Leket, the Food Bank for NYC calendar, Billion Oyster Project, Boston Harbor Now, KKL-JNF, the NYC dataset page, Maala terms, honeygrow); 2 answered 403 (the Food Bank for NYC volunteer page, which the agent opened, and the B Lab terms). A 403 to `curl` is bot protection, not proof the page is down. The other 49 rows were not re-opened; their status is as the agent reported it.

## 3. Recommended seeding method

Ranked. The first three act on opportunities; the fourth covers businesses.

1. **Fix X1 and keep the National Park Service feed (US only).** Measured: 51 days listed live and 172 in the trial (23 parks); the key never reaches the refresh job (`docs/MASTER-PLAN.md`, defect X1, task row X1). Cost: one small slice (X1 is already planned). Risk: the NPS pages read state no licence or limit (legal item 47); the feed carries parks, not neighbourhood nonprofits, and Israel has no equivalent.
2. **The organization posts its own days after a claim, helped by outreach.** The nonprofit door (L8a) and the SU1 invitation (`data/supply.json`, OFF, items 125 to 128) already exist; the hosts in 2.2 and 2.3 are the first people to ask. Each such day arrives with an exact date, address and the organization's own consent, which no public page gives. Cost: owner or staff time for each conversation; no per-row cost was measured, so it is unknown. Risk: slow; the research found posted days of 0 in both countries on 2026-11-10; 24 of the 39 hosts in the lists (7 of 20 in the United States, 17 of 19 in Israel) show no dated in-person schedule that could be posted.
3. **The organization's own calendar address (R1b), after a claim.** Free for the organization and no staff entry (items 45 to 50). Whether any of the 49 hosts publishes an iCalendar address was not checked; this is unknown and is a cheap next check. Switch `enabled` in `data/external_feeds.json` is ON; counsel's answers to items 45 to 50 are still to follow.
4. **Businesses: outreach only, through the founding-partner offer (L6a, `data/business_offer.json`).** A pledge needs a person at the business to accept it, and an offer needs terms and units only the business can write (section 1.2). Start with the consumer-facing rows rated H or M and a stated community-giving page, in the five outreach cities. Cost: owner or staff time; none measured. Risk: a business named before it agrees reads as an endorsement (section 4, item SR-5); eight of the ten Israeli businesses are national chains whose local branches may not have authority to sign.
- **Public datasets:** none qualifies today (2.4). The NYC volunteer datasets are stale (2024-01-25) and state no licence; no Israeli volunteer-day dataset is known.
- **Manual entry by staff:** not recommended for days or offers. A day typed from another organization's page copies a page whose terms bar it (2.2, 2.3) and invents a date the organization has not confirmed; an offer typed by staff invents the business's promise. It remains acceptable for the organization list in this report, which holds public facts only and lives outside the repository.

## 4. Items for Omer Hanegbi or Omri Siri

Per the organization rule, legal, terms and contract questions go to Omer Hanegbi or Omri Siri. The owner's instruction of 2026-11-13 (recorded in the project's session notes, not in `docs/LEGAL-DECISIONS.md`, which records only the owner's statement on delegated sign-off authority) is that questions go to the owner first, batched, and that the owner decides what reaches counsel. No answer is given here. Existing numbers are in `docs/PLAN.md`; new questions carry the prefix SR.

| No. | Question | Existing items |
|---|---|---|
| SR-1 | Every terms page read in section 2 either bars copying or commercial reuse without written consent or states no rule. May the site hold only an organization's name and a link to its own page, as item 60 does for platforms, and nothing else without its written consent? | 45, 46, 60 |
| SR-2 | Is a prospect list of incorporated organizations and public pages, kept outside the repository, enough from a privacy view, given that some pages show a staff name or a generic contact address that the list does not record? | 5, 49 |
| SR-3 | What agreement does a business sign to accept a pledge and write an offer, who may bind a business (an owner, a branch manager), and when does a pledge become binding? | 154, 155, 41 |
| SR-4 | May a business's name and logo appear on the offers wall on its own statement that it holds the rights, and is a written licence needed? | 66 (banner precedent), 158 |
| SR-5 | May an unsigned business be called "community-minded", "volunteer-friendly" or a "partner" on the strength of its own public page, a press article or a partner list on another organization's page, or must it have signed first? Section 2 rows rated L rest on search summaries only. | 41, 158 |
| SR-6 | May outreach to the organizations and businesses in section 2 be sent by email in the United States and in Israel, and what does each country's marketing-message law require (consent, opt-out, record)? | 125 to 128 |
| SR-7 | Does using National Park Service event text count as commercial republication, and does the API's stated absence of terms need a written reply from NPS? | 47 |
| SR-8 | The New York City volunteer datasets state no licence and the nyc.gov terms reserve City content. Which written permission must be asked from NYC Open Data? | 50 |
| SR-9 | Two public lists, the B Lab directory and the Maala ranking, bar robots and copying and need written approval for commercial use. Is a request for permission worthwhile, or should neither be used? | new |
| SR-10 | Israeli volunteer insurance and age rules appeared on four host pages (2.3). Does listing such a day make the site a referring body, and what must the day say? | 47(b), 47(c) |
| SR-11 | Several hosts in both countries (for example the Tel Aviv-Yafo Municipality and the Israel Cancer Association) are public bodies or statutory associations. Do special terms apply to listing or inviting a public body? | new |

Not asked here, already open and unchanged by this research: cash-equivalent gift cards and yearly caps (items 155 to 157), benefits-safe mode (item 157), and the licence for each nonprofit's own calendar (items 45 to 49).

## 5. Limits of this research

- The research agents read pages through a fetch tool that returns a model summary, not raw text; terms paraphrases are second-hand. Ten addresses were re-checked for their status only, not for their wording.
- Whether a host's schedule is a dated list or a portal that the fetch tool could not read is not always known; "unknown" means that.
- Business lists emphasize large and national companies because small local businesses rarely publish a community page that a search finds; no measurement of the share of small businesses with such a page was made.
- No figure for the cost of outreach, conversion or time per organization was measured; none is given.
- Dates: all pages were opened on 2026-12-01.
