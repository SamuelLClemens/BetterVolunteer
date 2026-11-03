# Research: identity providers, data sources and trademark searches (2026-10-30)

Collected by the expert-council planning session of 2026-10-30 (`docs/PLAN.md`, Owner's requests of 2026-10-30).
Every fact carries its link and the date read. "Read" means the page itself was opened in this session; "search
summary" means only a search engine's summary of the page was seen, so confirm it before relying on it. An unknown
is written as unknown. Nothing here is legal advice: the questions go to Omer Hanegbi or Omri Siri (`docs/PLAN.md`,
Legal review).

## 1. Identity and age providers (work item 4, slice ID1)

What the site keeps in every case: verified or not, over 18 or not, the date, the provider and the provider's
reference. Never an image, a document number or a name from the document.

| | Didit (chosen, kept switched off) | Veriff | Persona | Stripe Identity |
|---|---|---|---|---|
| Price per check | US$0.33 list for a full check (document US$0.15, passive liveness US$0.10, face match US$0.05, device and IP analysis); new prices from 1 November 2026 | US$0.80 (Essential), US$1.39 (Plus), US$1.89 (Premium) | about US$1 after the free allotment (search summary) | US$1.50 for document and selfie |
| Minimum | none on Free | US$49, US$99 or US$209 a month | from US$250 a month, 12-month minimum term | none |
| Free allowance | US$10 of credit a month on Free (about 30 full checks), for organizations that sign up with a work email | 15-day Premium trial with 50 live checks | Startup Program: a monthly allotment for one year (500 checks a month and eligibility limits per the help centre: search summary) | first 50 checks |
| Where data is processed | EU by default; the provider is a processor | unknown (confirm in the data processing agreement) | US or EU data centre, chosen by the customer (search summary) | United States, for every customer |
| Kept by default | a window we choose from 1 month to 10 years (1 year at most on Free; a new application starts at its plan's longest window, so set it to 1 month); delete any session by API at any time | 3 months on self-serve, then deleted (help centre, search summary); 2 years for US$0.30 more; deletion by API on Premium only | deleted after processing and the outcome (processor privacy policy, search summary) | biometric data removed within 1 year; images and extracted data typically kept 7 years; Stripe is an independent controller of part of it, so our redaction does not end Stripe's own copy |
| Israeli identity card | listed, including the biometric card, with passport and driving licence (Didit's Israel page, search summary; test in the sandbox) | unknown (230+ countries listed) | unknown | Israel is listed, but fields in Hebrew or Arabic script are not extracted |
| US driving licence | yes (220+ countries) | yes | yes | yes |
| Hosted flow and CSP | hosted page per session (confirm in the sandbox); no script on our pages | hosted no-code page on every plan | hosted flow (confirm) | hosted page (`url` on the verification session) |
| Accessibility | unknown | unknown | unknown | unknown |
| Sources (read 2026-10-30) | [pricing](https://docs.didit.me/getting-started/pricing), [retention](https://docs.didit.me/console/data-retention), [Israel page](https://didit.me/solutions/countries/israel/) | [pricing](https://www.veriff.com/pricing) (Self-Serve tab), [retention article](https://help.veriff.com/en/articles/11812438-what-are-the-data-retention-policies-for-veriff-s-self-serve-and-enterprise-plans-and-are-retention-durations-customizable) | [pricing](https://withpersona.com/pricing), [privacy policy](https://withpersona.com/legal/privacy-policy), [startup programme](https://withpersona.com/startups) | [product page](https://stripe.com/identity), [verification checks](https://docs.stripe.com/identity/verification-checks), [sessions and redaction](https://docs.stripe.com/identity/verification-sessions), [data handling](https://support.stripe.com/questions/managing-your-id-verification-information) |

CSP impact (all four): with a hosted page, our pages load no provider script, frame or connection. The one route
whose form POST redirects to the provider needs that provider's host in `form-action` (Chrome applies `form-action`
to a redirect after a form submission); every other route keeps the current policy. The provider's webhook calls our
server directly and needs a signing secret in Secret Manager (go-live track).

Accessibility check before the owner signs anything: run the sandbox flow with VoiceOver (iPhone), TalkBack (Android)
and at 200% zoom, in Hebrew and English, and record the result here.

## 2. Volunteering, nonprofit and job sources (work item 7)

| Source | Publisher | What it holds | Coverage | Updates | Access | Licence words (date read) | Cost | Privacy | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| [IRS Publication 78 data](https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads) | IRS | organizations eligible for deductible gifts | 1,255,081 US public charities (loaded) | monthly | zip download | no licence or restriction stated (`docs/PLAN.md`, Data sources, 2026-10-24) | free | names and cities of organizations | in use |
| [IRS EO BMF extract](https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf) | IRS | every exempt organization, with subsection, affiliation and foundation codes | 1,975,975 records (2026-10-24) | monthly | CSV per state | none stated (US federal publication) | free | organizations only | built in H6 (the group-ruling gap below): the four regional files `eo1.csv` to `eo4.csv`, read 2026-11-03: 1,975,975 records, 222,598 churches and subordinates that Publication 78 lacks, kept; street and care-of person never read |
| [Registrar of Amutot](https://data.gov.il/dataset/moj-amutot) | Ministry of Justice | registered amutot | 75,971 rows (loaded) | weekly | CKAN API | "Other (Open)", general data.gov.il licence (2026-10-30) | free | organizations only | in use |
| Public-benefit companies (same dataset, resource `85e40960-5426-4f4c-874f-2d1ec1b94609`) | Ministry of Justice | registered public-benefit companies (חל"צ) with number, names, status, city | 1,500 rows | last modified 2023-12-07 (stale) | CKAN API | "Other (Open)" (2026-10-30) | free | organizations only | built in H6, with a finding (2026-11-03): the amutot resource already holds 1,948 of these companies with newer statuses, so this older list only tells the kind and adds 52 numbers (39 active) the amutot resource lacks; 84 of the 1,448 numbers both hold disagree on active or not, the newer list wins |
| Proper-management certificates (same dataset, resource `cb12ac14-7429-4268-bc03-460f48157858`) | Ministry of Justice | per amuta and year: certificate requested, granted | 337,810 rows | modified 2026-10-25 | CKAN API | "Other (Open)" (2026-10-30) | free | organizations only | later: a quiet "proper-management certificate for <year>" line, wording to counsel |
| [Registrar of Endowments](https://data.gov.il/dataset/hekdeshot) | Ministry of Justice | public endowments (הקדשות) with number, name, purposes, status | 3,209 rows | modified 2026-10-27 | CKAN API | "Creative Commons Attribution" (2026-10-30) | free | organizations only | built in H6, with the attribution line; resource `f70898aa-9d47-47b2-b1bc-ec736b76bfe2` ("general information", 3,201 rows: file number, name, purposes, funding method, status), only number, name and status are read |
| [Volunteering coordinators in local authorities](https://data.gov.il/dataset/molsa-volunteering-coordinators) | Ministry of Welfare | named coordinators with mobile numbers and email addresses | 216 rows | 2025-06-17 | CKAN API | "Other (Open)" (2026-10-30) | free | personal data of named people | do not load (the general licence forbids use that harms privacy) |
| [Idealist Listings API](https://www.idealist.org/en/open-network-api) (VolunteerMatch merged into Idealist in January 2025, [FAQ](https://www.idealist.org/en/about/merger-faq)) | Idealist | volunteer opportunities | "80,000+" to "100,000" opportunities from "230,000 organizations" (vendor page, read 2026-10-30) | live | partner API | by agreement; no public licence (2026-10-30) | by inquiry: unknown | applications may carry personal data | recommended third: ask for terms and price; import nothing until a free tier or a cost the owner approves |
| [Points of Light Engage](https://engage.pointsoflight.org/faqs) | Points of Light | aggregated opportunities from many sources; a search API and widgets for partners (search summary) | unknown | unknown | partner API | unknown | unknown | unknown | ask with Idealist |
| [volunteer.gov](https://www.volunteer.gov/) | Federal Interagency Team on Volunteerism | federal natural and cultural resources opportunities | unknown | unknown | no public API or bulk download found (2026-10-30) | unknown | free to view | unknown | link only |
| [AmeriCorps open data](https://data.americorps.gov/) | AmeriCorps | research and programme data (Civic Engagement and Volunteering supplement), no opportunity listings (search summary) | US | yearly | Socrata | US government data | free | aggregate | not an opportunity source |
| [JustServe](https://www.justserve.org/) | The Church of Jesus Christ of Latter-day Saints | community service projects | 14,061 organizations, 16,285 projects added in 2022 (Church News, search summary) | live | no API or data licence found | terms not read: unknown | free | unknown | do not scrape; partnership only |
| Israeli volunteering platforms: [Lev Echad](https://levechad.org/), [Israeli Volunteering Council](https://ivolunteer.org.il/), the Ministry of Welfare's VOIS programme for foreign volunteers | various | opportunities and volunteer programmes | Israel | unknown | no open data feed found (2026-10-30) | unknown | unknown | unknown | partnership only |
| Nonprofit jobs | Idealist jobs (same partner API); no open Israeli jobs feed found | paid jobs | US, Israel | live | partner API | by agreement | unknown | applicants' data | waits for legal item 4 |

Recommendation (first three): (1) the IRS EO BMF, (2) the Israeli public-benefit companies and the Registrar of
Endowments, both free and official (slice H6); (3) a terms-and-price inquiry to Idealist and Points of Light for an
opportunity feed (slice R1 waits for it). No scraping against any site's terms; no paid source without the owner.

Register coverage gaps (work item 1):
- US: "Subordinate organizations exempt under group rulings are not separately listed in Tax Exempt Organization
  Search" (IRS, [eligible charitable donees](https://www.irs.gov/charities-non-profits/exempt-organizations-general-issues-eligible-charitable-donees),
  read 2026-10-30). Many churches are subordinates of a group ruling; churches are also not required to apply for
  recognition (IRS Publication 1828, not re-read in this session). Organizations that have not filed for two years may
  also be missing. The EO BMF lists subordinates with an affiliation code (field meanings in the IRS file description;
  confirm when building). A church in no list at all uses the document claim (G1c, built). Measured and built in H6
  (2026-11-03, `docs/PLAN.md` item 34): affiliation 9 is a subordinate in a group ruling and foundation 10 a church
  (IRS file description `eo-info.pdf`, January 2026); the file also says churches that never applied are not in it.
- Israel: public-benefit companies and endowments sit in separate resources (above); Ottoman associations and other
  forms: the amutot resource holds Ottoman associations too (column "שם אגודה עותומנית") and the public-benefit companies
  (checked in H6, 2026-11-03: 1,948 numbers with prefixes 51, 52 and 56); it has no type column, so a company is told
  by its number in the companies resource or the "(חל"צ)" ending of its name.

## 3. Avatar parts (work item 3, slice AV1)

| Style | Designer | Licence | Source (search summary, 2026-10-30) |
|---|---|---|---|
| Open Peeps | Pablo Stanley | CC0 1.0 | [DiceBear definitions licence list](https://github.com/dicebear/definitions/blob/master/LICENSE.md) |
| Lorelei, Lorelei Neutral | Lisa Wischofsky | CC0 1.0 | same, and the [npm page](https://www.npmjs.com/package/@dicebear/lorelei) |
| Notionists Neutral | Zoish | CC0 1.0 | same |

Confirm each style's own licence file when building; record designer, licence, source link and date beside the
parts. Some DiceBear styles are CC BY 4.0 or "free for personal and commercial use": use none of those without the
owner and counsel.

## 4. Trademark searches (work item 8; listed without conclusions)

Owners are named only when they are organizations; for a person, see the record.

US, [USPTO trademark search](https://tmsearch.uspto.gov/), field-tag mode, 2026-10-30. Record links:
`https://tsdr.uspto.gov/#caseNumber=<serial>&caseType=SERIAL_NO&searchType=statusSearch`.

| Query | Results |
|---|---|
| `CM:"better volunteer"` | none |
| `CM:bettervolunteer OR CM:/better.?volunteers?/` | none |
| `CM:"amplify your altruism"` | none |
| `CM:better AND CM:volunteer*` | 5: 98212396 A BETTER SPIRIT FOR A BETTER WORLD CHANGE YOUR BRAND MAKE A DIFFERENCE DONATE VOLUNTEER GET INVOLVED (live, registered, classes 25 and 33); 74106485 HANDS ON ATLANTA VOLUNTEERING FOR A BETTER ATLANTA (dead, cancelled, 42); 77722908 and 78594706 VOLUNTEER ENERGY marks of Volunteer Energy Services, Inc. (dead, cancelled, 4); 78614250 PRIVATEER FOOD PYRAMID (dead, abandoned, 41) |
| `CM:"better impact"` | 2: 90531962 BETTER IMPACT ADD YOUR INSIGHT. (live, registered, 42); 98782755 A BETTER IMPACT (dead, abandoned, 42) |
| `CM:bettergood OR CM:"better good"` | 17, of which live: 97906721 BETTERGOOD (registered, 42, Carr Engineering, Inc.); 99288204 BETTER GOOD (registered, 41, Beyond Creative, LLC). Dead: 13 BEST BETTER GOOD (UnionTools, Inc.), BURGERS FOR THE BETTER GOOD, MOREBETTERGOOD.COM |
| plain word search `better volunteer` (any word) | top results are single-word VOLUNTEER marks in unrelated classes; also 97122349 VOLUNTEER HUB (live, registered, 42, Carr Engineering, Inc.) |

Not run: a design-code search for the figure (flying person, cape, globe head). Counsel's searcher should run it.

Israel, [Israel Patent Office trademark search](https://trademarks.justice.gov.il/), "contains the phrase", 2026-10-30.
Multi-word queries match any word, so single words were searched.

| Query | Results |
|---|---|
| `volunteer`, `bettergood`, `altruism` | none |
| `התנדב` | 1: 386647 מועדון המתנדבים (owner מועדון המתנדבים בע"מ), registered (filed 2025-09-03, registered 2026-04-12, expires 2035-09-03), class 35 |
| `עדיף` | 10: 115738 and 115741 I.C.C. ADIF כ.א.ל. עדיף (כרטיסי אשראי לישראל בע"מ, registered, classes 9 and 36, expire 2028-11-05); 373064 מאוחדת עדיף + (קופת חולים מאוחדת, registered, 44, expires 2034-04-09); closed: 106336 and 106360 ADIF עדיף, 106331 and 106355 VISA ADIF ויזה עדיף (כרטיסי אשראי לישראל), 279562 עדיף (מטרו-נת בע"מ, 35), 107659 עדיף בטלפון (בזק, 38), 210257 מאוחדת עדיף (44) |
| `better` | 9 pages (about 225 marks); the first page holds no volunteering mark; the rest is not reviewed (counsel's searcher) |

## 5. Capacity prices (work item 10; the plan is in `docs/PLAN.md`)

| Service | Free limit | Next step | Source (date read) |
|---|---|---|---|
| Neon Postgres | 1 GB storage per project (writes are blocked above it), 100 CU-hours per project a month, 5 GB egress | Launch: US$0.35 per GB-month, US$0.106 per CU-hour, no monthly minimum | [neon.com/pricing](https://neon.com/pricing) (read 2026-10-30) |
| Resend | 3,000 emails a month, 100 a day | Pro US$20 a month for 50,000; US$35 for 100,000 | [resend.com/pricing](https://resend.com/pricing) (read 2026-10-30) |
| Cloud Run (request-based billing, Tier 1 region) | 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests a month | US$0.000024 per vCPU-second, US$0.0000025 per GiB-second, US$0.40 per million requests | [Cloud Run pricing](https://cloud.google.com/run/pricing) (search summary, 2026-10-30) |
| Cloud Storage, europe-west1 | no Always Free allowance outside us-east1, us-west1 and us-central1 | Standard about US$0.025 per GB-month | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) (search summary of a localized copy, 2026-10-30) |
