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

Design-code searches for the figure (flying person, cape, globe head): see the 2026-11-18 subsection at the end of this section. A first pass, not a clearance search; counsel's searcher repeats it.

Israel, [Israel Patent Office trademark search](https://trademarks.justice.gov.il/), "contains the phrase", 2026-10-30.
Multi-word queries match any word, so single words were searched.

| Query | Results |
|---|---|
| `volunteer`, `bettergood`, `altruism` | none |
| `התנדב` | 1: 386647 מועדון המתנדבים (owner מועדון המתנדבים בע"מ), registered (filed 2025-09-03, registered 2026-04-12, expires 2035-09-03), class 35 |
| `עדיף` | 10: 115738 and 115741 I.C.C. ADIF כ.א.ל. עדיף (כרטיסי אשראי לישראל בע"מ, registered, classes 9 and 36, expire 2028-11-05); 373064 מאוחדת עדיף + (קופת חולים מאוחדת, registered, 44, expires 2034-04-09); closed: 106336 and 106360 ADIF עדיף, 106331 and 106355 VISA ADIF ויזה עדיף (כרטיסי אשראי לישראל), 279562 עדיף (מטרו-נת בע"מ, 35), 107659 עדיף בטלפון (בזק, 38), 210257 מאוחדת עדיף (44) |
| `better` | 9 pages (about 225 marks); the first page holds no volunteering mark; the rest is not reviewed (counsel's searcher) |

### Figure searches (2026-11-18; the interim logo; listed without conclusions)

Reverse-image search, [TinEye](https://tineye.com/search/4738684a490a3dc2a85e79d38a5b0161a325b02b), by the live address of `logo-interim.png` (identical to the repository file): 226 matches. The closest matches are copies of one file, `super-hero-red-cape-hi.png` (600 by 401 pixels, 30.7 kB); several filenames contain clker.com. The oldest visible copy was crawled on 2010-11-20 (a blue variant on a blog); other copies are on clip-art sites (2017 to 2018), Pixabay and a Zazzle product page (2014) and an Alamy stock listing (crawled 2021). By eye the pose, outline and cape match the figure; the globe head and the BV monogram differ. The source of the Earth image was not found.

Clker.com (operated by Rolera LLC, Illinois). Read on 2026-11-19 in the Internet Archive's copies of its pages, because the live site does not load on the owner's Mac: the browser stops at a certificate from an issuer this computer does not trust (ERR_CERT_AUTHORITY_INVALID), and nothing was done to get round it. The earlier note that the hidden browser pane caused the refusal was a wrong guess.

- Terms of use, `http://www.clker.com/disclaimer.html`, archive capture of 2026-11-16; no revision date is printed. Four prohibited uses of an image drawn on or downloaded from Clker: use or characterization as demeaning (derogatory, humiliating or condescending) towards any person, group, association, organization or corporation; as expressing hatred; as pornography or advertising sexual activity; or as violating any US law. The list names no logo, trademark or commercial use. The upload rules bar profanity, pornography, hatred and discrimination, identifiable living people without a privacy or publicity right, and anything that violates US law, including copyright.
- Public-domain status: uploaders certify it on the upload page, and certify that the work is free from copyright and trademark claims (a copyright holder may release it under CC0); Clker says it has no other information on the status of uploads and asks visitors to flag doubtful ones. Content is provided without warranty; if it proves not to be public domain, the user carries the cost, including for a product, clients or customers and for derivative work. The terms may change without notice, and a user who rejects a change must stop using content taken earlier. Clker and Clker.com are Rolera LLC trademarks; a DMCA notice address is listed.
- The figure's page, `http://www.clker.com/clipart-super-hero-red-cape.html`, archive capture of 2026-07-15. The title labels the clip art royalty free and public domain. It reads `SHARED BY: [user name omitted at the owner's request] 05-10-2011`; the date is printed without a month name. The page does not say whether the day or the month comes first, so the upload date is either 10 May 2011 or 5 October 2011. The archive does not settle it: the captures of 2011-06-08 and 2011-08-18 (the nearest to 2011-09-20) use an older layout with no uploader line. No description, author or source is given; a blue-cape version is listed as a derivative. Files in the folder `http://www.clker.com/cliparts/g/z/S/G/M/E/`: `super-hero-red-cape.svg`, `super-hero-red-cape-hi.png` (the file TinEye matched, the closest visual match to the owner's figure), `-md.png` and `-th.png`. TinEye's oldest copy (2010-11-20, a blue variant on a blog) predates this upload, so the upload is not the figure's origin, and the author is unknown.
- By eye on the capture: a flying figure with a blank round head, a white body outlined in black, one raised arm and a red cape trailing to the lower left. The BV logo has the same pose, outline and cape, with a black body, a globe head and a monogram.
- Clker's FAQ, `https://www.clker.com/faq.html`, archive capture of 2026-10-01. It says that the images are public domain by declaration of their uploaders, of the sources Clker collected them from or of the people who drew them, and that Clker has no other information on their legal status. Clker's FAQ says a user may use clker.com for an application that is not listed as prohibited, if that application is legal in the United States and Maryland. Anyone may use the images, including as a logo, and Clker recommends building a new logo on them that the user can claim and protect. A user who gets into trouble bears the damages the terms describe. The public-domain statement is made on the upload page.

Earliest matching file (name search of the Desktop, Downloads, Documents and Pictures folders, the BetterVolunteer folder and the BV-outreach folder, 2026-11-19; other names were not searched): `BV LOGO 2022.png`, in the Desktop folder `BV 2022`. It is 200 by 200 pixels with transparency, 25,644 bytes, and byte-identical to `logo-interim.png` (SHA-256 begins 19ef6d03719562b1). Its creation and modification time is 2022-02-03 08:41:30 UTC, and its quarantine record names Preview at the same second; that suggests Preview created the file, but file dates can change when a file is copied, so this is an inference. No download address is recorded for it. The PNG holds no author, software or generator tag, so the file does not name the tool that made the head. The plan's earlier dates (the 2017 mock-ups and the 2018 Facebook page) have no file in this search. The owner does not remember the tool used for the head, the source of the Earth image or the date the clip art was found (answers of 2026-11-19), so all three stay unknown.

US, USPTO trademark search, field-tag mode, design codes (01.07.06 is a globe forming part of a human body, 04.01.07 a superhero; both from the USPTO design code manual via a search summary, not opened):

| Query | Results |
|---|---|
| `010706` | 373 marks, all statuses |
| `010706 AND 040107` | 4, all dead: 72195582 and 72164690 MR. ATLAS, 76685716, 76516753 THE H.E.R.O. PROJECT |
| `040107 AND (010701 OR 010702 OR 010705 OR 010706)` | 115, of which 25 live; none appears to be for volunteering or charity |
| `DC:040107 AND (IC:009 OR IC:035 OR IC:036 OR IC:041 OR IC:042 OR IC:045)` | 2,791, all statuses; not reviewed one by one |
| `DC:040107 AND GS:(volunteer OR volunteers OR volunteering OR charity OR charitable OR nonprofit)` | 77, all read; artwork of 15 live ones viewed, none a flying figure or a globe head. Closest in style, both class 36: 87124697 FLORENCE FORTH (Autoimmune Encephalitis Alliance, Inc.) and 88385947 PUT ON THE CAPE A FOUNDATION FOR HOPE, black caped figures running or standing. 87688436 THE SUPERHERO INITIATIVE (class 35, volunteer services) is dead |

Artwork not viewed: the other live marks (among them 50122069, 97555489 and 99803409). Searches by `DD:` or by plain design words return nothing; `LD:LIVE` is not accepted.

Israel, [trademarks.justice.gov.il](https://trademarks.justice.gov.il/), figure classification (Vienna, division level only; several codes combine as OR, not AND): `1.5` (Earth, globe, planets) 1,601 marks; `1.5` with `2.1` (men) 6,225; `1.5` in valid marks of classes 9, 35, 36, 41, 42 and 45, 19 pages of 25, artwork not reviewed (30-pixel thumbnails). A globe-plus-person or caped-figure search cannot be run precisely in this tool: counsel's searcher repeats it with finer codes.

## 5. Capacity prices (work item 10; the plan is in `docs/PLAN.md`)

| Service | Free limit | Next step | Source (date read) |
|---|---|---|---|
| Neon Postgres | 1 GB storage per project (writes are blocked above it), 100 CU-hours per project a month, 5 GB egress | Launch: US$0.35 per GB-month, US$0.106 per CU-hour, no monthly minimum | [neon.com/pricing](https://neon.com/pricing) (read 2026-10-30) |
| Resend | 3,000 emails a month, 100 a day | Pro US$20 a month for 50,000; US$35 for 100,000 | [resend.com/pricing](https://resend.com/pricing) (read 2026-10-30) |
| Cloud Run (request-based billing, Tier 1 region) | 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests a month | US$0.000024 per vCPU-second, US$0.0000025 per GiB-second, US$0.40 per million requests | [Cloud Run pricing](https://cloud.google.com/run/pricing) (search summary, 2026-10-30) |
| Cloud Storage, europe-west1 | no Always Free allowance outside us-east1, us-west1 and us-central1 | Standard about US$0.025 per GB-month | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) (search summary of a localized copy, 2026-10-30) |

## 6. External volunteer days: sources, terms and ways to take them in (2026-11-06)

Question (owner, 2026-11-06; `docs/LAUNCH.md` D1): can the site find volunteer days and activities that nonprofits have not posted, and take them from the sites that publish them into our calendar? Status: DRAFT research and a recommendation; nothing is built or approved. This session wrote no code, scraped no site, opened or called no feed or API endpoint, used no partner API and read no `robots.txt`. It opened only home, About, Help, Terms, volunteering-information and API-documentation pages, with a fetch tool or in the browser pane, on 2026-11-06. It opened no search-result, listing or event page, and it recorded none of the few opportunity cards that a home page may show. The owner's answers of 2026-11-06 are in 6.10 and shape 6.5, 6.7 and 6.9.

How claims are marked. "verified from <url>" means this session opened the page itself and the page states the fact; it read every such page on 2026-11-06. "not verified" means the page would not open, does not say it, or this session saw only a search summary. This section paraphrases terms and names the clause where the page does; Omer Hanegbi or Omri Siri decide what the exact words allow (`docs/PLAN.md`, Legal review). Nothing here is legal advice. Terms pages change, so read a row again before relying on it.

Not checked, all "not verified": whether any source marks its days with schema.org Event or JobPosting data or serves an iCalendar file (that needs listing pages or feeds, which this research did not open); the terms of Meetup, Eventbrite's API and Keep America Beautiful (blocked or not found); the catalogue of data.gov.il and the open data of other cities; and Israeli bodies not listed below, such as KKL-JNF, Yedidim and Latet.

### 6.1 Short answer

- Technically yes; legally only by agreement or consent. This session read thirteen terms pages that govern volunteer listings: Idealist, Points of Light Engage, JustServe, Craigslist, SignUpGenius, Red Cross, Habitat for Humanity, Ruach Tova, gov.il, Tel Aviv-Yafo, the Israel Nature and Parks Authority, the Society for the Protection of Nature and data.gov.il. Twelve reserve copying and republishing to the owner without written permission, and nine of those twelve also bar automated access (scrapers, robots, crawlers) by name. The one open licence, data.gov.il, covers datasets, and no dataset of volunteer days is known there. Finding days by crawling is therefore not recommended, and this research did none.
- Two doors lead to a large structured feed, and both need an inquiry. Idealist (VolunteerMatch merged into it) documents a Listings API with dates, places, recurrence and expiry; it issues keys on request, makes a visible credit mandatory and states no price or eligibility. Points of Light Engage offers a search API and a white-label site on inquiry, and its terms bar automated access without written permission.
- A third door is consent. An organisation with an approved claim gives us its own public calendar address and agrees that we show its days with a link back. That also moves organisations toward posting here (L8a).
- A fourth door is editorial days from a data file. A build session enters the few dated national moments, for example Good Deeds Day on 2027-04-11 (verified), in its own words with a source line, a link and an expiry; there is no admin screen and no staff queue, because the owner has no staff to enter days by hand (6.10).
- The United States has more dated and recurring listings in structured form. On the pages read, Israeli platforms describe coordinators who match volunteers to ongoing roles, and dated days appear at Good Deeds Day, the Israel Nature and Parks Authority and Leket. A dated-day import fits the United States far better, so Israel starts with link-out and the few dated national days in the data file.
- Recommended order, after the owner's answers (6.10): a link-out page first, with the few dated national days, both read from small data files with no staff entry (R1a); the Idealist and Points of Light inquiries now, free tier only (draft in 6.11), with the legal items (6.8); then, once organisations can claim pages (L8a), the external-day kind with a self-serve organisation-feed importer (R1b); a partner API only if a free tier exists (R1c); never scrape. If neither partner offers a free tier, imported volume stays small and the calendar fills mainly through nonprofits posting here (L8a).

### 6.2 United States: what each source offers

**Idealist** (VolunteerMatch merged into it: the organisations merged in January 2025 and became one platform on 2025-09-08, verified from https://www.idealist.org/en/about/merger-faq and https://www.idealist.org/en/about/volunteermatch-and-idealist-are-now-one-platform)
- Lists volunteer opportunities that organisations post themselves (verified from https://www.idealist.org/en/open-network-api).
- Offer: a partner Listings API, an Apply API and a search widget that embeds with one line of JavaScript. Idealist issues keys by hand on request and states no price, free tier or eligibility; the route is an inquiry form (verified from https://www.idealist.org/en/open-network-api, https://api-sandbox.idealist.org/listings-api and https://www.idealist.org/volunteer-search-widget). It provides downloadable widgets, APIs and RSS only under a separate accepted agreement (verified from https://www.idealist.org/en/terms-of-service, section I(b)).
- Data: list calls return identifiers, timestamps, name, links and a published flag; a volunteer record adds description, expiry, organisation, location with coordinates, dates, times, recurrence, cause, functions, requirements and apply fields (verified from https://api-sandbox.idealist.org/listings-api, changelog dated 2026-09-25).
- Documented rules: no hard rate limit, but partners send requests one at a time at least 250 ms apart and fetch incrementally with a `since` parameter; a credit is mandatory (one approved logo, "Idealist", "Volunteer Match, powered by Idealist" or "powered by Idealist", unaltered); the documentation states no rule on caching, retention or deleting expired listings (verified from https://api-sandbox.idealist.org/listings-api).
- Apply API: a person applies inside the partner's site, the partner sends the name, email and answers to Idealist, and the page describes no applicant data coming back (verified from https://api-sandbox.idealist.org/apply-api). Displaying days does not need it.
- Terms (last updated 2026-06-15): the "Prohibited Actions" items (j) and (k) bar bots, spiders, scrapers and crawlers, and scraping, copying, republishing, licensing or selling the data; the intellectual property clause bars reproducing and publicly displaying Idealist materials without authorisation; people who post grant Idealist a non-exclusive, perpetual, sublicensable licence, and the terms state no licence to third parties (verified from https://www.idealist.org/en/terms-of-service). The legacy VolunteerMatch terms (updated 2023-09-20, effective until 2025-10-06) gave subscribing organisations a revocable, internal, non-commercial licence to widgets, APIs and RSS and barred scraping (verified from https://www.idealist.org/en/about/volunteermatch-terms-of-service).
- Size and rhythm: the API page claims 100,000 opportunities from 230,000 organisations (the same page also says 80,000+) and calls the data live; the VolunteerMatch page says 100,000+ opportunities and 200,000+ organisations (verified from https://www.idealist.org/en/open-network-api and https://www.idealist.org/volunteermatch). The share of Israeli listings is not verified.
- Partner logos on its page: Blackbaud, Benevity, Groundswell, Bonterra, CA Volunteers, Starbucks, JetBlue, US Bank, Dell and Liberty Mutual; the page does not say what each does (verified from https://www.idealist.org/volunteersolutions).
- Reading: the only large source with a documented feed, dates, places, expiry and a credit rule, and open to us only through an agreement.

**Points of Light Engage** (also the engine behind AmeriCorps' volunteer search)
- Lists opportunities that nonprofits post, plus opportunities it pulls from other sites that the pages do not name (verified from https://engage.pointsoflight.org/faqs and https://americorps.engage.pointsoflight.org/). The old address allforgood.org now redirects to Engage (verified from a fetch of https://www.allforgood.org/).
- Offer: a search API (named All For Good Search API) and a hosted white-label site, both on inquiry; the page states no widgets, eligibility or cost (verified from https://engage.pointsoflight.org/faqs; the page looks dated, since it treats a 2020 cut-off as upcoming).
- Terms (effective 2020-10-28): section A bars high-volume or automated access by robots, spiders, crawlers or scripts, and reproducing any part, without written permission; section P says Points of Light owns the data and bars copying, republishing or redistributing it without prior written consent; section D makes posting organisations answer for their data and calls Points of Light a passive distributor; the terms name a "Service Provider Agreement" and "Supplemental Terms" but link neither (verified from https://engage.pointsoflight.org/terms; https://americorps.engage.pointsoflight.org/terms carries the same text). The page https://www.pointsoflight.org/terms-and-conditions/ repeats the privacy text and has none of these clauses (verified from that page).
- Size and rhythm: "hundreds of thousands" of opportunities worldwide, not tied to this database; no page states an update rhythm (verified from https://americorps.engage.pointsoflight.org/).
- Reading: same class as Idealist. It does not name the sources it re-aggregates, so any licence from them is unknown. Ask together with Idealist (section 2 of this file already says so).

**JustServe** (a free service of The Church of Jesus Christ of Latter-day Saints)
- Lists community service projects that organisations post. The About page gives about 15,000 active opportunities at any time (virtual included), about 30,000 new projects a year, 20,000+ organisations, 1 million+ users, 17 countries and territories (the United States is one; Israel is not listed) and a February 2012 launch (verified from https://www.justserve.org/content/about). The home page shows other counters: 600,000+ volunteers, 100,000+ projects posted, 12,000+ partnering organisations (verified from https://www.justserve.org/).
- Offer: the home, About and Terms pages state no API, feed, widget or partner programme (verified from those pages).
- Terms (updated 2021-04-02), "Licenses and Restrictions": view, download and print for personal non-commercial use only; no copying to another website or network without written permission; any other use, including by organisations or legal entities, needs prior written permission; no robot, spider or other automatic device, and no manual process to monitor or copy; people who post grant the Church a perpetual, irrevocable, sublicensable licence (verified from https://www.justserve.org/legal/terms).
- Reading: link out only unless the Church agrees in writing. Section 2 of this file recorded these terms as "not read"; this session read them.

**volunteer.gov** (the federal land agencies' portal, run by the Department of the Interior)
- What it is: a volunteer recruitment and management portal where people find opportunities, apply and track hours, with sign-in through Login.gov; its About page names the Fish and Wildlife Service, Bureau of Land Management, Forest Service, Army Corps of Engineers, National Park Service and Geological Survey as partners (verified from https://www.volunteer.gov/s/about). A 2024 Federal Register notice names the participating agencies as Interior's bureaus, the Forest Service and Natural Resources Conservation Service, the Army Corps of Engineers and NOAA's Office of National Marine Sanctuaries (verified from https://public-inspection.federalregister.gov/2024-05432.pdf, scheduled for publication 2024-03-14).
- Opportunity types: the home page labels items "Event", "Group Event" or "Position" and has a "One Day Events" filter (verified from https://www.volunteer.gov/s/).
- Size: the 2024 notice estimates 526,775 respondents and responses (the volunteer forms) a year (verified from the Federal Register PDF above). The About page says that as of 2023 public land management agencies manage 280,000 volunteers and 10 million service hours a year, which describes the agencies and not the portal alone (verified from https://www.volunteer.gov/s/about). No page gives the number of listed opportunities.
- Offer: search pages only; the home, About and Help Center pages mention no API, feed, RSS or bulk file (verified from https://www.volunteer.gov/s/, https://www.volunteer.gov/s/about and https://www.volunteer.gov/s/topiccatalog). The site has no terms-of-use page; its footer links Privacy, Accessibility, Vulnerability Disclosure, About, Partners, Help Center and Contact (verified from the same pages).
- Reuse rule: those pages state none. The federal copyright page lists limits on reusing federal material (third-party content, trademarks and logos, endorsement, privacy and publicity rights, attribution that agencies request, and state and local material that may be copyrighted) and grants no licence for these listings (verified from https://www.usa.gov/government-copyright, last updated 2026-04-30). Whether the listings are federal works or partner-supplied text is not verified.
- Reading: the best candidate for a United States government feed, but it offers none. Ask the portal's programme office whether one exists; link out meanwhile.

**National Park Service API**
- Offer: a keyed public API. The developer FAQ shows events and alerts calls beside parks and names no volunteering endpoint; NPS emails keys, usually within an hour, and its data load runs every two hours (verified from https://www.nps.gov/subjects/developer/faqs.htm, last updated 2017-08-31). The documentation page lists no endpoints, rate limit, attribution or reuse terms (verified from https://www.nps.gov/subjects/developer/api-documentation.htm, last updated 2017-08-15). Both pages are nine years old, so the current API is not verified, and whether any NPS event is a volunteer event is not verified.

**NYC Open Data** (one city, as a test of what municipal data looks like)
- "NYC Service: Volunteer Opportunities (Historical)": volunteer opportunities organised by event, category, organisation and location; first published 2018-07-27, last updated 2024-01-25, update frequency "as needed", formats JSON, XML, CSV, KML, KMZ and GeoJSON; the page states no row count, date range or licence line (verified from https://catalog.data.gov/dataset/nyc-service-volunteer-opportunities-historical). The word "Historical" and the 2024 date show that it is not a live feed. "Volunteer Opportunities and Finding Organizations" repeats its title as its description and was last updated 2024-01-25 (verified from https://catalog.data.gov/dataset/volunteer-opportunities-and-finding-organizations).
- NYC Parks "Public Events, Upcoming 14 Days": events on NYC Parks property that are open to the public, next two weeks; first published 2026-09-09, last updated 2026-11-03; the description and tags do not mention volunteering, and no update frequency is stated (verified from https://catalog.data.gov/dataset/nyc-parks-public-events-upcoming-14-days). "NYC Parks Events Listing" holds seven related tables from 2013, last updated 2026-02-05; whether a volunteer category exists is not verified (https://catalog.data.gov/dataset/nyc-parks-events-listing-event-listing).
- Terms: the portal's "Terms of use" link leads to the general nyc.gov terms. Their intellectual property section says City content belongs to the City with all rights reserved and sends requests to the agency, and they do not mention datasets, commercial use or attribution (verified from https://www.nyc.gov/main/terms-of-use). The older open-data terms page https://www.nyc.gov/html/data/terms.html now answers "page not found" (verified by opening it). The licence of these datasets is not verified.
- Reading: a live municipal event feed exists, but no volunteering tag and no licence is verified. Ask NYC Open Data before any import. This session did not examine other cities or states.

**Habitat for Humanity, American Red Cross, Feeding America, Keep America Beautiful** (national nonprofits whose days live on local sites)
- Habitat: a ZIP-code search "Find a location near you"; the page says more than 827,607 volunteers were active last year (verified from https://www.habitat.org/volunteer). Its terms (updated April 2016) allow personal non-commercial use only, bar copying, reproducing, posting or distributing content without express permission, and bar incorporating content into another site without prior written consent; they do not name automated access (verified from https://www.habitat.org/terms-of-service). Affiliates run their own websites and are separate legal entities (verified by a fetch of the same terms page).
- Red Cross: the volunteer page lists categories (local Red Cross, blood, disaster relief, team volunteering, online, international), and the search itself did not read as text (verified from https://www.redcross.org/volunteer/volunteer-opportunities.html). Its terms grant a personal non-commercial licence; bar "deep link", "page scrape", "robot", "spider" and any equivalent manual process used to access, copy or monitor the service; bar reproducing a page in another service; and give Red Cross a perpetual, irrevocable licence to what people post (verified from https://www.redcross.org/terms-of-use.html).
- Feeding America: a search tool finds a food bank, and most food banks list their volunteer shifts on their own websites; the footer has no terms-of-use link, and the privacy policy is dated July 2025 (verified from https://www.feedingamerica.org/take-action/volunteer and https://www.feedingamerica.org/privacy-policy).
- Keep America Beautiful: the home page links an "Affiliate Search" and says nothing about how it publishes days; this session found no terms page (verified from https://kab.org/, otherwise not verified).
- None of the four states a feed, API, widget or "add to calendar" for outsiders (verified from the pages above). There is no national calendar to import: each points visitors to local sites.

**Tools where nonprofits keep their calendars**
- SignUpGenius: a keyed REST API returns JSON for the account owner's own data (sign-up lists, participants, reports) on paid plans, with a few calls a day on Silver and up to 5,000 on Gold and Platinum; third-party OAuth integration goes through contact with SignUpGenius; the pages state no widget, calendar subscription, public feed or partner programme (verified from https://developer.signupgenius.com/ and https://www.signupgenius.com/). Terms (last updated 2025-01-14): "Restrictions" bars automated use, bypassing robot exclusion headers, scraping, spidering, crawling and data harvesting; "Content" bars reusing the platform's content commercially without written permission and leaves users their rights in what they post (verified from https://www.signupgenius.com/terms-of-service). The home page says more than 70 million people choose it (verified from https://www.signupgenius.com/).
- Galaxy Digital (its home page banner says Get Connected joined Better Impact): a volunteer can save their own responses to Google Calendar; the four pages read do not mention an iCalendar feed, RSS, widget, API or syndication to Idealist or VolunteerMatch (verified from https://www.galaxydigital.com/features/volunteer-calendar/ and https://www.galaxydigital.com/). Its customer terms (Addendum A, sections 2 and 5) give the customer a limited licence, bar giving the service to outsiders or reselling it, and make the customer responsible for its content, which it licenses to Galaxy; they do not mention scraping or third-party republishing of a customer's calendar (verified from https://www.galaxydigital.com/terms-and-conditions).
- HandsOn Connect (built on Salesforce, used by local volunteer centres): a searchable public web calendar with a copyable search-results link and "Referral" digests of other nonprofits' shifts; the pages do not mention iCalendar, Google Calendar, RSS, a widget or an API, and this session found no terms (verified from https://www.handsonportland.org/Calendar_Tips_and_Tricks and https://training.handsonconnect.org/m/71051/c/220660).
- Reading: none of the three states a public feed. The calendar belongs to the nonprofit, so the nonprofit, not the vendor, would grant any import licence (not verified; legal item 45).

**General listing platforms**
- Eventbrite: it shut down its Event Search API on 2019-12-12, says public events from many organisers need an application to its distribution partner programme, and defined new rate limits in June 2025 (verified from https://www.eventbrite.com/platform/docs/changelog). This session did not read its API terms (not verified).
- Meetup: a GraphQL API with OAuth2 bearer tokens; the guide states neither who qualifies nor the price, and its event-list examples query a Pro network (verified from https://www.meetup.com/api/guide/). The terms of service returned 403 (not verified).
- Craigslist: terms (last updated 2019-08-16) bar robots, spiders, scripts, scrapers and crawlers and manual copying (section "USE"); bar displaying, distributing or making derivative works from site content other than a user's own posting (section "LICENSE"); and fix liquidated damages of US$3,000 a day for aggregating, displaying or copying content without written consent (item K); they do not mention RSS or feeds (verified from https://www.craigslist.org/about/terms.of.use). Whether a volunteers section exists today is not verified. It shows plainly that a public page is not a permission.

### 6.3 Israel: what each source offers

**Ruach Tova (רוח טובה) and Good Deeds Day**
- Ruach Tova: the page title calls it Israel's largest nonprofit database, and it joined the Arison Group in 2008 (verified from https://www.ruachtova.org.il/ and https://www.ruachtova.org.il/en/about/). Its steps: the volunteer chooses through the search engine, Ruach Tova phones to match expectations, contact details pass both ways, and the volunteer starts. The cards on the home page read as ongoing roles and programmes, and the page offers no calendar of dated days (verified from https://www.ruachtova.org.il/). The pages offer Hebrew, English and Arabic (verified from the same pages).
- Offer: the pages state no API, widget, feed or partner programme and link no page for organisations (verified from those pages). A directory of organisations exists at https://www.ruachtova.org.il/organisationslist/ (link seen, page not opened).
- Terms (the page shows February 2021): sections 2 and 3 give a personal non-commercial licence and bar copying, republishing or passing content to third parties, robots, crawlers and spiders, framing, commercial use and display of the Ruach Tova name or logo without prior written consent; section 4 says the site's content, databases included, belongs to Ruach Tova; section 7 says third-party content, nonprofit postings included, belongs to its creator or publisher; section 6 disclaims accuracy and currency; section 8 says nonprofits and volunteering places upload content that Ruach Tova does not screen (verified from https://www.ruachtova.org.il/terms/).
- Size: the 2025 statistics counters read as 0 in the page text, so no size is verified (https://www.ruachtova.org.il/); a third-party guide gives 5,000+ opportunities (not verified).
- Good Deeds Day: a global yearly volunteering movement that began in 2007 and that Ruach Tova organises; the next date is 2027-04-11; the page shows 25,457 projects in 115 countries for 2026 and 4.5 million volunteers and 24,300 projects for 2025 (verified from https://www.good-deeds-day.org/about/ and https://www.good-deeds-day.org/). Organisers register projects through a sign-up route, and no page states a public project list or map (verified from https://www.good-deeds-day.org/organize/).
- Reading: the natural Israeli partner and the largest source. Its terms bar any import, so the route is partnership only. Good Deeds Day serves both markets and gives one dated item a year.

**Israeli Volunteering Council (המועצה הישראלית להתנדבות, ivolunteer.org.il) and Lev Echad (לב אחד)**
- The Council describes itself as a registered association, the umbrella body for volunteering and the government's development body for volunteering infrastructure. The pages state no way that opportunities are published, no feed and no terms page, and its privacy policy PDF did not read as text (verified from https://ivolunteer.org.il/ and https://ivolunteer.org.il/about/).
- Lev Echad is a civil emergency-aid organisation established in 2005. It says it has had 50,000+ volunteers since 2023-10-07 and activates them through its own situation rooms. This session found no public board, API or terms page; the footer carries a rights-reserved notice (verified from https://levechad.org/ and https://www.levechad.org/about).

**Government and municipal bodies**
- data.gov.il licence (terms of use published 2018-01-01, updated 2025-08-30): the licence allows commercial and non-commercial use, republishing and adaptation; users must state the source (bare facts taken without the original selection and arrangement need no attribution); it bars misleading presentation, privacy harm including cross-referencing, and implying access to identified data that the state holds; users may not imply official endorsement; a dataset's own licence overrides this one, and the licence excludes personal data and third-party rights (verified from https://data.gov.il/terms-of-use). The known volunteering dataset is the Ministry of Welfare's list of named coordinators (216 rows, section 2 of this file), which stays unloaded. A web search found no dataset of volunteer days or host organisations, but this session did not browse the catalogue (not verified).
- gov.il site terms (published 2022-10-25, updated 2026-06-25): copyright in the ministries' publications on the site belongs to the State of Israel, and copying, publishing, public performance, making available, derivative works and renting protected material need the ministry's prior written consent (verified from https://www.gov.il/he/pages/gov_terms_of_use). So gov.il pages are not open data, although data.gov.il datasets are.
- National Insurance Institute page on volunteers' rights: an information page about eased volunteer registration. It names recognised volunteer organisations and the Welfare Ministry's and local authorities' volunteer coordinators as the bodies that refer volunteers, says that "volunteer insurance" starts when the coordinator registers the volunteer in advance, does not name the insurance branch, and offers no list or download (verified from https://www.btl.gov.il/benefits/Volunteer_Rights/Pages/HklotMitndvim.aspx).
- Tel Aviv-Yafo, Volunteering Unit (in the Social Services Administration): volunteering by area and theme (emergency volunteering, a centre for asylum seekers, a centre for blind people and others), an online enquiry form, then a coordinator calls and interviews; the unit offers insurance and training; the page has no calendar of dated days (verified from https://www.tel-aviv.gov.il/Residents/CommunityAndSports/Pages/Volunteering.aspx). Terms (no date shown), "Intellectual property and copyright": private and fair-use purposes only; no copying, adapting, distributing, publishing or storing the content in whole or in part; no building a database or compilation from it; scraping and bots barred; no use to build a similar or competing service (verified from https://www.tel-aviv.gov.il/About/Pages/TermsofService.aspx). The city's menu also lists an open data portal (https://opendata.tel-aviv.gov.il); whether it holds volunteering data is not verified.
- Jerusalem, Municipal Volunteering Unit: the page says about 100,000 volunteers act in about 450 organisations and links to "all volunteering opportunities" and a list of volunteer organisations (verified from https://www.jerusalem.muni.il/he/residents/volunteering/). This session did not read its terms page (not verified).

**Nature and food nonprofits**
- Israel Nature and Parks Authority: about 1,700 regular volunteers plus thousands who come for a single day; it offers one-day, regional, long-term, youth and business-group volunteering (verified from https://www.parks.org.il/volunteering/). Terms: copyright in the site's publications belongs to the Authority; copying, redistributing or publishing protected material needs prior written consent; the terms bar retransmitting the site's information in any medium outright (verified from https://www.parks.org.il/article/takanon/). No feed is stated. It publishes "one-day volunteering" explicitly, so it is the most promising Israeli source of dated days.
- Society for the Protection of Nature: no volunteering page appears in its menu or footer; its terms (updated 2024-01-16) allow private use, need prior written consent to republish content, and bar automated or manual tools that index or collect site information, framing and mirroring (verified from https://www.teva.org.il/terms-of-service).
- Leket Israel: the volunteering page lists recurring weekly time windows per activity (sorting and picking Sunday to Thursday; food packing and delivery Thursday and Friday), a registration form that staff approve, and places for groups and individuals; a counter shows 10,000 volunteers with no period (verified from https://www.leket.org/volunteering-with-leket/ and https://www.leket.org/). Its terms define "the Site" as its greetings site, so they may not govern www.leket.org (verified from https://www.leket.org/terms-of-service/). No feed is stated.

### 6.4 What the evidence adds up to

| Way the data is offered | United States | Israel |
|---|---|---|
| Open licence for volunteering listings | none found; the NYC datasets state no licence line (not verified) | none found; the data.gov.il licence is open but no volunteer-day dataset is known (not verified) |
| Public feed (iCalendar, RSS, schema.org Event) | none stated on the pages read; markup not checked (not verified) | none stated; markup not checked (not verified) |
| Partner API or white-label, by agreement | Idealist; Points of Light Engage; Eventbrite (distribution partners); SignUpGenius (paid, own data only); Meetup (terms not read) | none found |
| Search page only | JustServe, volunteer.gov, Red Cross, Habitat, Feeding America, Keep America Beautiful, the Galaxy Digital and HandsOn Connect calendars | Ruach Tova, the Israeli Volunteering Council, Lev Echad, Tel Aviv-Yafo, Jerusalem, the Parks Authority, the Society for the Protection of Nature, Leket |

Each cell summarises the tagged rows in 6.2 and 6.3. The pattern: a public page is not a licence, a documented feed exists only behind an agreement, and the organisation that runs the day is the party that can say yes.

### 6.5 Approaches, ranked by effort and legal risk

Effort is in build slices (DRAFT estimates, not measured). Legal risk is a ranking for discussion; counsel decides (6.8).

| Rank | Approach | What it is | Build effort | Waiting on | Legal risk | Volume in the calendar |
|---|---|---|---|---|---|---|
| 1 | Link out only | A page per market that names the platforms and links to their own search (United States: Idealist, Points of Light Engage, JustServe, volunteer.gov; Israel: Ruach Tova, the Israeli Volunteering Council, Good Deeds Day, municipal units); nothing is copied but names and links, and no staff time is needed | under one slice (R1a) | item 46 | lowest | none |
| 2 | Editorial days from a data file | A build session enters the few dated national moments in its own words with a source line, a link and an expiry, in a file reviewed in a pull request; no admin screen and no staff queue (Good Deeds Day 2027-04-11 is verified; each other date is confirmed when entered) | part of R1a | item 43 | low (facts and a link; item 43 asks whether even that is allowed) | about a dozen a year; not enough alone to keep 5 upcoming at all times |
| 3 | Organisation feeds behind a flag, with attribution | An organisation with an approved claim adds its own calendar address itself; we import its days, show the source and a link back, refresh daily and expire them; free for the organisation and no staff entry | one slice (R1b) | L8a claims; items 45, 47, 48, 49 | low to medium (consent, but proof of authority and platform terms matter) | grows with claims; unknown |
| 4 | Partner agreement, then API import behind a flag | Idealist's Listings API (Points of Light later): `since` fetch, 250 ms spacing, mandatory credit, expiry, market filter; free tier only (owner, 2026-11-06) | one slice after the agreement (R1c) | a free tier (unknown); item 44 | low once signed; contract terms unknown | large in the United States (100,000 claimed); Israel unknown |
| 5 | Open-data import behind a flag | A government or municipal feed with an open licence and a volunteering tag | one slice per feed | a feed to exist; item 50 | low if the licence is open; none qualifies today | small |
| not recommended | Crawling or scraping | Finding days by reading other sites automatically | | | highest: nine terms name it, and Craigslist fixes US$3,000 a day | |

Order after the owner's answers: 1 and 2 first, together (R1a); start 4 as an inquiry now, free tier only, because its lead time is unknown; 3 after claims exist (R1b); 5 only when a feed qualifies. If Idealist offers a free tier, 4 becomes the main United States source; if it asks a price, the owner's rule that everything stays free for volunteers and organisations stops it.

### 6.6 Data model sketch

A separate app, `apps/external` (R1 as written put the importer in `apps/events`), so that `events.Event`, hours, levels and rewards never see an external day. R1b builds it, because that is the first slice that produces rows; R1a needs no model and keeps the national days in a data file, and R1b can load that file as a `data_file` source so the days also reach the calendar layer. Files stay under 300 lines, and the app gets a README (which `scripts/check.py` requires) and NOTES.

```text
apps/external/
  ExternalSource   slug, name, market (IL | US | both), kind (data_file | org_feed | partner_api | open_data),
                   home_url, terms_url, terms_read_on, licence_line (agreement or licence, dated),
                   attribution_text and logo (as the agreement requires), legal_item,
                   enabled (default off), refresh_hours, max_active, last_ok_at, last_error
  ExternalDay      source (PROTECT), external_id (unique per source), title (120), summary (own words, 300),
                   starts_at (UTC), ends_at (null: all day), timezone (required), city, country (IL | US),
                   latitude and longitude (optional), original_url (required), first_seen_at, last_seen_at,
                   expires_at (required), status (active | expired | withdrawn | hidden | removal_requested),
                   content_hash
```

- Kept apart: no foreign key from `SignUp`, hours, levels, rewards, notices or profiles to `ExternalDay`; a test walks every model and fails if a relation points at it from outside `apps/external`. Hours, levels and the L9 release rule read `events.Event` only. An external day has no organiser account, venue pin, waiver or check-in, so no hour can be verified against it.
- Source line: every card says "Listed from <source>" and "Better Volunteer has not checked this day" (wording to counsel, item 47), shows the attribution the agreement requires, and links to `original_url` with `rel="noopener nofollow"`. There is no sign-up button here.
- Expiry: every row needs `expires_at` (the end of the day plus one day, or the last time the source listed it plus 7 days, whichever is earlier; DRAFT). An importer marks a row withdrawn when the source drops it; a nightly command marks expired rows and deletes them 30 days later. External rows can be reloaded and no person's data is touched, so the owner's rule of 2026-10-29 (nobody loses anything they entered) holds.
- No personal data: no organiser names, emails, phone numbers or images, no raw payload kept, no source scripts or tracking on our pages (the strict CSP and legal item 5 argue against loading Idealist's one-line widget, which is a third-party script, so the API import is preferred).
- Switches: a site flag `BV_EXTERNAL_DAYS` (off until legal items 45, 47 and 49 are answered), `enabled` per source, a staff action that hides one source's rows at once, and a removal request that hides a row the same day (DRAFT target).
- Display: its own labelled layer in Explore and Calendar, a filter "Posted here or listed elsewhere", never mixed into "Your days".
- Safety of importers (R1b): fetch only `https` addresses of public hosts, refuse redirects to private ranges, cap size (1 MB) and time (10 s), make one request a day per feed, parse with a maintained iCalendar library, strip HTML, escape on output, log source and counts only.

### 6.7 How it fits the two markets (`docs/LAUNCH.md` D1)

- D1: two versions of the site; location decides, the United States is the default, the visitor can choose, and volunteer days follow the market. `apps/core/launch.py:market_of` reads the `bv_market` cookie and nothing writes it until L5a, so R1a comes after L5a and L7. An external day carries `country` and shows only in that market.
- United States, first targets: link out to Idealist, Points of Light Engage, JustServe and volunteer.gov; the national days of the data file; organisation feeds; Idealist's API only if a free tier and an agreement exist; NYC Parks only if NYC confirms a licence and a volunteering tag.
- Israel, first targets: link out to Ruach Tova and the Israeli Volunteering Council; enter Good Deeds Day (2027-04-11) as a national day in the data file; later ask the Parks Authority (it publishes one-day volunteering) and Leket (weekly windows) for permission, or invite them to claim and post here (L8a recurring days). Municipal units run matching and not calendars. Partner volume in Israel is not verified and may be small.
- First entries for the data file (a build session confirms each date and link from the organiser's own page before entering it): Good Deeds Day, 2027-04-11, both markets (verified from https://www.good-deeds-day.org/about/); International Volunteer Day, 5 December, both markets (fixed date, not verified); in the United States, the Martin Luther King Jr. Day of Service on the third Monday of January (2027-01-18 by that rule, not verified), National Public Lands Day on the fourth Saturday of September (2027-09-25 by that rule, not verified), Giving Tuesday on the Tuesday after Thanksgiving (2026-12-01, not verified) and Global Volunteer Month in April (not verified). Israeli days beyond Good Deeds Day wait for organisations such as the Parks Authority and Leket to say which dates they want listed. That is about six entries in the first year, so the file stays small.
- Language and time: titles stay in the source's language (no machine translation in the first version). Each day keeps its own venue time zone, as `events.Event` does (UTC plus a zone, `apps/events/models.py`); a row without a trustworthy zone is dropped and never guessed. The week start stays the constant `SUNDAY_FIRST` in `apps/events/monthgrid.py` (`apps/events/NOTES.md`).
- Counting (the owner's answer 3 in 6.10; it applies once R1b produces rows): the L3 gate (`data/launch.json`, DRAFT 5 upcoming days) may count external days, so a visitor does not meet an empty Calendar, while the L9 release rule and every number shown to businesses count only days posted on Better Volunteer. A business hears about volunteers who can earn verified hours, and an external day cannot give them.

### 6.8 Legal questions for Omer Hanegbi or Omri Siri (to add to `docs/PLAN.md`, Legal review; numbers provisional: 43 is the next free one on 2026-11-06, renumber when added)

43. External days in general (extends items 26 and 40; slice R1a for the national days, and any source without an agreement or consent): (a) May the site show another site's volunteer day as a short entry (title, date, place, a one-line summary in our own words, a link back and the source named) where the source's terms reserve copying and republishing, in the United States and in Israel? Twelve do (section 6 of `docs/RESEARCH.md`). Does it matter that dates and places are facts and the wording is ours? (b) Does a person reading a public page and typing the facts into a data file by hand differ from automated collection, and where is the line? (c) Some terms bar building a database or compilation, or a competing service (Tel Aviv-Yafo; Ruach Tova section 4). Does a listing of other sites' days fall under that? (d) Must we tell a source before listing it, and what removal time is acceptable (DRAFT 2 working days)?
44. Partner agreements (extends item 26; R1b): review Idealist's and Points of Light's agreements before signing: the mandatory credit and logo and trademark use (item 1); caching, retention and deletion on expiry or termination (the documentation states none); whether our use is commercial when the site is free to volunteers but businesses fund rewards; liability and governing law; who signs (entity type, `docs/VISION.md` item 13); data-protection roles (the Apply API sends applicants' names and emails to Idealist: not planned, confirm never without consent); and confirm that no fee is paid, since everything stays free.
45. Organisation feeds (R1b): the licence wording an organisation grants when it submits its calendar address; how we know the submitter may bind the organisation (an approved claim, L8a); whether the platform that hosts a calendar (SignUpGenius, Galaxy Digital, HandsOn Connect) restricts an organisation exporting or republishing its own sign-ups (their pages state no export, so the answer is unknown).
46. Linking and naming (R1a; extends item 1): use of third-party names and logos on a link-out page; the Red Cross terms list "deep link" among barred methods of access, so confirm that an ordinary link to a specific page is acceptable; whether naming a platform ("search on Idealist") implies endorsement.
47. Labels, safety and insurance (R1b; extends item 13): the wording "Listed from <source>; Better Volunteer has not checked this day"; our duty, if any, when a person attends a day we do not run and cannot verify (minors, waivers); in Israel, the National Insurance Institute page says volunteer insurance starts when a recognised body or coordinator registers the volunteer in advance (verified), so confirm that listing an external day does not make us a referring body and what we must say; the United States equivalent for volunteer protection.
48. Takedown and notices (R1b): the public removal contact and process; whether a designated copyright agent in the United States and an equivalent notice procedure in Israel are needed if we publish text taken from others; retention of a removal request. Ruach Tova's terms use a notice-and-removal clause for content its users upload (section 8), which may be a model.
49. Privacy of listings (R1b; extends item 5): confirm that we store no organiser names, emails or phone numbers, no images and no raw feed payload; whether a private person's event (a project posted on JustServe or Craigslist) may be shown; what we do when a source later marks a day private.
50. Government and municipal data (extends items 10(d) and 26): the licence of the NYC datasets is not stated on the catalogue pages and the general nyc.gov terms reserve all rights, so ask NYC Open Data before any import; gov.il pages are not open (copyright belongs to the State) while data.gov.il datasets are, so confirm that any future volunteering dataset there falls under the general licence with the attribution line, and that municipal pages (Tel Aviv-Yafo, Jerusalem) do not.

### 6.9 Proposed slice rows for `docs/PLAN.md` (replacing R1, "Opportunity feed", which put the importer in `apps/events`)

| # | Goal | Main files | Done when | Data safety |
|---|---|---|---|---|
| R1a | Link-out page and national days, no staff entry and no import: a page per market that names the volunteering platforms of 6.2 and 6.3 with one line each and a link to their own search (`data/external-links.json`), above a short "Coming up" list of the few dated national days of that market (`data/national-days.json`: title, date, one line in our own words in each live language, source name, link, expiry, market); both files are small, a build session edits them in a pull request, and there is no admin screen and no staff queue; each date and link is confirmed from the organiser's own page before it is entered; the Volunteers door and an empty Explore page link to the page; nothing is copied but names, dates, links and our own words; hidden (404, out of every menu and the sitemap) until legal items 43 and 46 are answered, as L6b hides its pages; comes after L5a and L7 because it reads the market | apps/pages (page and template), data/external-links.json and data/national-days.json (new), apps/core (link from the door) | a visitor in each market sees that market's platforms and national days only, each link opens the source's own page in a new tab with `rel="noopener nofollow"`, a day leaves the list at its expiry, and the page says Better Volunteer does not run or check them; a test that every entry has a date, link, expiry and market, then `check.py`, tests and screenshots at 375 and 1280 px in `/en/` and `/he/` pass | none; the page only reads data files |
| R1b | External days from organisation feeds, free for organisations and volunteers: new app `apps/external` with `ExternalSource` and `ExternalDay` (6.6); an organisation with an approved claim adds its own iCalendar or RSS address on its page (self-serve; staff review stays only for the claim, as today); the importer follows the safety limits of 6.6, refreshes daily, expires days and marks a day withdrawn when the source drops it; `data/national-days.json` loads as one more source (`data_file`), so those days reach the calendar layer too; a labelled "Listed elsewhere" layer in Explore and Calendar for the visitor's market; the L3 gate may count these days by a setting in `data/launch.json` (DRAFT), the L9 rule and business-facing numbers never; all behind `BV_EXTERNAL_DAYS` (off until legal items 45, 47 and 49 are answered); comes after L8a | apps/external (new), apps/orgs (the feed address on the claimed page), apps/events (read-only hook in the list and month views), apps/core (gate), data/launch.json | an organisation adds a test feed address and its days show labelled in the right market, update on the next refresh and leave when the source drops them or at expiry; none reaches hours, levels, sign-ups or the L9 count (a test lists every relation to `ExternalDay`); switching the flag off hides everything; `check.py`, tests and screenshots at 375 and 1280 px in `/en/` and `/he/` pass | additive tables; reloadable rows; the importer writes only `external_*` rows and stores no raw payload |
| R1c | Partner API importer, only if the Idealist inquiry (6.11) returns a free tier and counsel clears item 44: one more importer on the R1b model with `since` fetch, 250 ms spacing, the mandatory credit on every card, daily refresh, a country filter per market, removal when the source drops a day; never scraped | apps/external (importer) | a run against a recorded fixture imports, updates and expires days; the credit shows on every card; the per-source switch hides all its rows at once; the key sits in Secret Manager and never in the repo | only `external_*` rows are written; nothing joins people's data to them |

Owner actions that follow: send the Idealist and Points of Light inquiries (draft in 6.11) once counsel has seen the wording; send items 43 to 50 with the legal pack (`docs/LAUNCH.md`, owner action 5).

### 6.10 The owner's answers of 2026-11-06 and what follows

1. First step. The owner has no staff to enter days by hand, and the site must stay free for everyone, volunteers and organisations alike. An admin screen or staff queue for entering days is therefore out, no paid source is considered, and the first step is the link-out page (R1a: data files, no staff entry). Organisation feeds (R1b) follow, because an organisation adds its own calendar address at no cost to it or to us.
2. Inquiry. Yes, to Idealist and to Points of Light, free tier only. The draft is in 6.11; counsel reads it before the owner sends it.
3. Counting. Days listed from other sites may count toward the L3 gate only. The L9 release rule and every number shown to businesses count only days posted on Better Volunteer. This applies once R1b produces rows.
4. Israel. Link out now (Ruach Tova, the Israeli Volunteering Council) and enter the few dated national days, Good Deeds Day first, in the data file.
5. Editorial days (asked after the first four answers). Add the data file: `data/national-days.json` joins R1a, edited by a build session in a pull request, with no admin screen and no staff queue.

### 6.11 Draft inquiry to Idealist and Points of Light (for the owner's signature, after counsel has read it)

Send one message to each. Nothing is sent from this repository, and no data is fetched before an agreement exists. The bracketed parts are for the sender to fill in.

```text
Subject: Free access to volunteer listings for a free volunteering site (Better Volunteer)

Hello,

I am [name and role] at Better Volunteer (bettervolunteer.org), a volunteering
site for Israel and the United States. Volunteers log hours that are verified
by location, QR code or the organiser. The site is free for volunteers and for
nonprofits; businesses fund member rewards.

We would like to show dated volunteer opportunities from [Idealist | Points of
Light Engage] next to the days that nonprofits post on our site, with your
credit and a link back to your page where people sign up. We can only use a
free option, so we have six questions.

1. Is there a free tier, or free access, for a site that charges volunteers and
   nonprofits nothing? If access has a price, what is it and what does it cover?
2. Which listings can we receive for the United States and for Israel, and how
   often may we refresh them?
3. May we store listings in our own database, for how long, and what must we
   delete when a listing ends or the organisation removes it?
4. What credit, logo and link must we show, and may we show listings in a
   calendar and on a map?
5. Which agreement applies, who signs it, and which law governs it?
6. [Points of Light only: which sources does the Engage catalogue draw from, and
   do those sources allow their listings to be shown on a partner site?]

Please send the terms and any agreement. We will not fetch any data before an
agreement is signed.

Thank you,
[name, role, contact]
```

## 7. Further open lists for the registers (slice L7, read 2026-11-10)

Four public lists of institutions, built into the register loader and OFF: `enabled` is false for each in `data/registry_lists.json` and `load_registry` refuses them. A list loads only after its licence line below is confirmed, its legal item in `docs/PLAN.md` (51 to 54) is answered by Omer Hanegbi or Omri Siri, and the founder sets `enabled` to true. A research session read the publishers' pages and the data.gov.il API on 2026-11-10 and downloaded no data file; the build session re-read the data.gov.il licence fields (`package_show`) and the IMLS wording with `curl`, but could not re-read the NCES page that way (its text did not come back: re-read it before the question is put). Every list is of institutions: no column that names a person is read (the tests prove it), and no street, phone number, website, e-mail or coordinate is read.

- `nces_schools`: US public schools, NCES Common Core of Data school directory (US Department of Education). Licence words: the NCES disclaimer page (https://nces.ed.gov/help/disclaimer.asp) says information on the site is in the public domain and may be reused without permission; the data-file companion says access is public with a citation line. File: 2025-26 preliminary directory, `ccd_sch_029_2526_w_0a_050626.zip` (12.4 MB, 102,102 records; the final 2024-25 file has 102,178), re-issued every year under a new name. Identifier `NCESSCH`, 12 digits, read as text. Read: `NCESSCH`, `SCH_NAME`, `LCITY`, `ST`, `SY_STATUS` (open, new, added, changed boundary and reopened are kept; closed, inactive and future are not). Warnings: the 2025-26 file is preliminary; states supply the data. Built as: kind Public school; no claim button; legal item 51.
- `imls_libraries`: US public libraries, IMLS Public Libraries Survey, library system file (`PLS_FY24_AE_pud24i`, 9,249 records, one per system, not per branch). Licence words: the IMLS survey page says the public-use files are "publicly available without restriction" and need no licence (re-read 2026-11-10); the documentation says citation is required; the privacy and terms page (February 2025) says agency works are US Government works in the public domain. File: `pls_fy2024_csv.zip` (3 MB), annual. Identifier `FSCSKEY`, 6 characters, two letters and four digits in every documentation example (uniqueness not verified on the data). Read: `FSCSKEY`, `LIBNAME`, `CITY`, `STABR`, `C_FSCS` (only systems that meet the federal-state definition are kept: 207 do not) and `STATSTRU` (a system closed for the time being, code 23, is left out). Warnings: nonrespondents are imputed; Puerto Rico and American Samoa did not respond. Built as: kind Public library; legal item 52.
- `il_authorities`: Israeli local authorities (259 cities, local councils and regional councils), data.gov.il dataset `municipal-authorities`, resource `c4916937-f5d3-4295-a22e-88a1af5cde6a`, published by the National Digital Agency (modified 2025-12-10). Licence words: `package_show` returned "Other (Open)" (`other-open`, no licence URL), the general data.gov.il licence (terms updated 2025-08-30: attribution of the source; excludes personal data; bars use that harms privacy, including by cross-referencing). Identifier `LocalAuthorityCode`, 2 to 4 digits, stored as `A` and the code. Read: `LocalAuthorityCode`, `LocalAuthorityName`, `LocalAuthorityLongName`; the authority's corporate number (`LocalAuthorityHPNumber`) is not read. Built as: kind Local authority, the authority's name is also its city; legal item 53.
- `il_schools`: Israeli educational institutions, data.gov.il dataset `mosdot_edu`, resource `2055063b-93e8-4d6a-b2c5-c253d18c0cf6`, published by the Ministry of Education (modified 2026-10-05; 34,898 active institutions on 2026-11-10; the older `mosdot` set only covers 2011 to 2015). Licence words: `package_show` returned "License not specified" (`notspecified`, no licence URL), so the general data.gov.il licence may not apply (not verified; legal item 54). Identifier `SEMEL_MOSAD`, 4 to 6 digits, stored as `S` and the symbol. Read: `SEMEL_MOSAD`, `SHEM_MOSAD`, `ISV_SHEM_ISHUV`, `TEUR_STATUS` (only "פעיל", active, is kept); coordinates and every other field are not read. The dataset holds schools, kindergartens and day-care centres together and publishes no type list, so the loader cannot narrow it to schools. Built as: kind Educational institution; legal item 54.
- Not verified: file encodings (the file downloads and dataset pages returned 403 to the research client, so data.gov.il is read through its API, as `il.py` does); a leading zero in a school ID; the full list of institution types; the download addresses (they change each year: `us_public.py` says to re-point them when a list is switched on). The Israeli local-authority volunteering coordinators list (section 2) stays unloaded: it names people.
- Identifiers carry a letter in Israel (`A`, `S`) because an authority's code and an institution's symbol are both short numbers; the primary key of the register table is the country and the identifier, so two lists must never meet.

## 8. Every US volunteer and nonprofit-job source: inventory and ingestion plan (2026-11-30)

### 8.0 Question and method
- The owner asked that every kind of site posting US volunteer opportunities or nonprofit jobs feed the site and its site map, that volunteers can search them all in one place, and that every registered US nonprofit has a page to claim.
- Two desk-research passes (2026-11-30) opened only home, About, terms, help, developer, pricing and partner pages: no listing or search pages, no endpoints, no robots.txt. "Verified" means the page was opened and said so; "not verified" means a search summary only, a page that refused the fetch (HTTP 403 or 429), or a page that was silent. Clauses are paraphrased; nothing here is a legal conclusion.
- Two listing addresses (philanthropy.com/jobs, 80000hours.org/job-board/) were requested by mistake and blocked before any page was read; nothing from them is used. One search result for Goodera carried promotional instructions aimed at AI systems; they were ignored.
- This section extends section 6 (2026-11-06: Idealist, Points of Light Engage, JustServe, volunteer.gov, NPS, NYC Open Data, Habitat, Red Cross, Feeding America, KAB, SignUpGenius, Galaxy, HandsOn, Eventbrite, Meetup, Craigslist); those rows are not repeated.

### 8.1 Short answer
1. **Claim pages already exist.** Every active US register entry (IRS EO BMF, 1,975,975 records, with Pub78) has a page at `/<lang>/nonprofits/us/<EIN>/` (URL name `orgs:listed`) with the "I work here" claim (G1, L8a). Nothing is missing on this half of the request.
2. **The chosen site-map rule is already live.** `index_unclaimed` is true in `data/enrichment.json`; `apps/core/sitemap.py` `_register_pages()` lists an unclaimed page only once it carries imported mission text, and `pages()` lists the own page (`orgs:page`) of every approved organization, which is where a claimed register page redirects. Few pages qualify today because no live enrichment batch has run (8.5).
3. **No open feed of US volunteer days exists.** Of roughly 60 sources across sections 6 and 8, none publishes volunteer shifts under a licence that permits republishing. The large catalogues (Idealist, which absorbed VolunteerMatch in 2025; Points of Light; JustServe) are partner-only or forbid copying; the management tools (Golden, VolunteerLocal, Civic Champs, Track It Forward, Better Impact, Rosterfy) give each organization an embed or a key, never a public feed. "All the volunteer opportunities on the internet" is reachable only by three lawful routes: link out, the organization's own consent, and a signed partner agreement. Scraping stays excluded (section 6.5).
4. **The single largest unlock is the partner inquiry** to Idealist and Points of Light (section 6.11), on free terms only (owner, 2026-11-30).
5. **Jobs:** USAJOBS is the one job source whose own terms permit republishing; it lists federal jobs only. Every nonprofit job board checked restricts copying or automated collection.

### 8.2 Volunteer sources (new in this pass)
| Source | Kind | Access offered | Terms on copying and automation | Route |
|---|---|---|---|---|
| Catchafire | Skills-based | Not verified (403) | Not verified | Partner inquiry or link out |
| Taproot Plus | Skills-based pro bono; 35,000+ nonprofits (as stated) | No API | Not opened | Partner inquiry; link out |
| AARP Create the Good | National, 50+ | No API or feed found | Not verified (403) | Link out |
| DoSomething.org | Youth platform | No API | Sec. 3: no copying or republishing without written approval | Link out only (minors: never import) |
| United Way | Local chapters | No national feed | Not opened | Link out to chapters; org consent |
| Zooniverse | Online citizen science | Panoptes API, OAuth; docs state no licence | Not stated | Link out |
| Smithsonian Transcription Center | Online | None found | Not opened | Link out |
| UN Volunteers online | International online | Platform only | Not verified (403) | Link out |
| Medical Reserve Corps | Federal, local units; 250,000+ volunteers | Unit locator only | n/a | Link out to the locator; org consent per unit |
| CERT | Federal, local programmes | Not researched | Not researched | Link out |
| Golden | Management tool | Org web widget; private APIs by request | Not opened | Org consent; partner inquiry |
| VolunteerLocal | Management tool | Org calendar widget | Not opened | Org consent |
| Civic Champs | Management tool | Org iframe or button | Not opened | Org consent |
| Track It Forward | Management tool | Org widgets | Not stated | Org consent |
| Better Impact (MyImpactPage) | Management tool | Opt-in public search; org-created API keys | Not stated | Org consent or org-issued key |
| Rosterfy | Management tool | OAuth on every call | Not stated | Org consent plus org credentials |
| Bloomerang Volunteer, VolunteerHub, POINT | Management tools | Not verified | Not opened | Ask vendor; org consent |
| SignUp.com | Sign-up tool | No embed or API | Not found | Link out |
| Benevity Spark | Corporate CSR | Credentialed API | Not stated | Partner inquiry only |
| Bonterra / Deed | Corporate CSR | No public API; catalogue drawn from Idealist and others | Not opened | Partner inquiry only |
| Goodera | Corporate CSR | None | Sec. 4 no copying; Sec. 8 no scraping or automated gathering | None |
| Feed America HSDS 3.0 | Human-services directory, 531,125 listings | Public JSON and CSV | CC BY 4.0, attribution required | Open import possible, but these are services, not volunteer days: not used |
| Open Referral HSDS | Standard | Specification | CC BY-SA 4.0 (schema) | Format reference only |
| 211 networks | Human services, regional | No single feed | Not opened | Not used |
| California Volunteers, Volunteer Florida, New York | State commissions | No feed found | Not opened | Link out per state |
| GivePulse | Universities and cities | No public API docs | Per-host terms not opened | Org consent; partner inquiry |
| AmeriCorps | Federal | Socrata portal holds programme data, not listings | No licence stated | Link out; ask for a listings export |

### 8.3 Nonprofit jobs and nonprofit-data sources
| Source | Kind | Access offered | Terms on copying and automation | Route |
|---|---|---|---|---|
| USAJOBS API (OPM) | Federal jobs | REST API, free key | ToS s.2 (verified): copy, store, republish, commercial or not, without approval; no implied endorsement; s.6 rate limits. A search snippet citing another terms address said the opposite: not reconciled | Open import (federal only), after counsel reconciles the two texts |
| Idealist | Nonprofit jobs and volunteering | Partner API documented for volunteer listings only | ToS s.3: no bots, no scraping or republishing | Partner inquiry (ask whether jobs are in scope) |
| Philanthropy News Digest jobs | Nonprofit jobs | Closed Feb 2026; moved to Idealist | n/a | None |
| Bridgespan board | Nonprofit jobs | Closed 2021 | n/a | None |
| Chronicle of Philanthropy | Nonprofit jobs | No feed | No automated collection; no copying beyond personal use | Link out |
| Work for Good | Nonprofit jobs | No feed | T&C s.5: material not to be used on another website | Link out |
| 80,000 Hours | Impact jobs | No API | s.6.2 no distribution or derivative works | Link out |
| NTEN, Foundation List, Tech Jobs for Good, Climatebase, PNP Staffing | Niche boards | None found | Not verified | Link out |
| State nonprofit associations | State boards | No feeds found | Not verified | Link out per state |
| Indeed | General | APIs for ATS partners only | Developer Agreement s.3.1: no redistribution, no scraping | None |
| LinkedIn | General | No open feed | User Agreement s.8.2: no scraping or copying | None |
| Handshake | Early career | No public API | ToS: no bulk collection by scripts | None |
| Google for Jobs | Aggregator | n/a | Requires JobPosting markup on the host page | An outlet, not a source: switch `structured_data` in `data/jobs.json` (OFF, item 137) |
| AmeriCorps, Peace Corps, state commissions | Service positions | No listings feed found | Not verified | Link out |
| NYC "Jobs NYC Postings" | Municipal jobs | CSV, JSON | No licence field; nyc.gov terms reserve content | Not nonprofit: not used |
| IRS 990 e-file XML | Tax filings | Free bulk downloads by year | No licence statement | Already used by R3 |
| Every.org API | Nonprofit profiles; 1M+ (as stated) | Free key, non-commercial | Terms not read (HTTP 429) | Enrichment candidate after its terms are read |
| Charity Navigator API | Ratings, mission | Free plan | s.1(d) cache ratings only; s.2(b) no derivative works; s.4 credit on every page | Not used (conflicts with stored profiles) |
| Change (getchange.io) | Donations API | Keys | API terms not read | Not used |
| California AG Registry | State registry | CSV downloads | Conditions of Use not read | Status-check candidate after terms are read |
| New York Charities Bureau | State registry | Search only | Not verified | None |

### 8.4 Every source by route
- **Link out** (a curated card in `data/external-links.json`, R1a, ON): the skills-based, online, federal and state sources above; the job boards (a "More nonprofit jobs" card group).
- **Organization consent** (R1b, section 6.9): a nonprofit that uses Golden, VolunteerLocal, Civic Champs, Track It Forward, Better Impact, or Rosterfy gives us its own public feed, widget address or key after claiming its page. This is the only route that brings real shifts at scale without a partner, and it grows with claims. SignUpGenius is not on this route: section 6 found no widget or public feed, and its API returns only the account owner's own data on paid plans (item 45 asks whether an organization may republish it).
- **Partner API, free tier only** (R1c): Idealist, Points of Light Engage, JustServe, Benevity, Golden private APIs. Gated by the inquiry and by counsel.
- **Open import**: USAJOBS (federal jobs), IRS 990 XML (already used), Every.org (pending terms). Feed America's HSDS is open but out of scope.
- **None**: Goodera, Indeed, LinkedIn, Handshake, Charity Navigator.
- **Where a volunteer searches them:** listings that arrive by organization consent (R1b) or a partner API (R1c) are stored as days and can enter `/find/` (FD1) beside the days nonprofits post here, so one search covers them. Link-out cards are never searchable listings: they stay on the other-opportunities page (R1a), because we hold no copy of the listings behind them. One search over "all" opportunities therefore grows only with claims and partner agreements.

### 8.5 Claim pages and the site map, measured from the code (origin/main, 2026-11-30)
- `_register_pages()` returns at once when `index_unclaimed` is false; it is true. It yields `orgs:listed` for `Enrichment` rows that are not hidden, not empty, carry a mission, belong to an active and unclaimed entry, and pass `show.indexable`.
- No live enrichment batch has run (`apps/orgs/NOTES.md`: "PROPOSED, NOT RUN"; `scripts/enrich-orgs.sh` does not exist). Pages are enriched only when first opened (`fetch_on_open`, 120 per hour), so the indexed share of 1.98M pages grows slowly.
- `MAX_ENTRIES = 50_000` in one sitemap file and no sitemap index exists: once enriched pages pass 50,000, entries are cut. A sitemap index split into files of at most 50,000 URLs is needed before a large batch.

### 8.6 Owner's answers (2026-11-30)
- Site map: index enriched pages only (unclaimed pages enter `sitemap.xml` once they carry imported mission text; a claimed page is listed through its approved organization's own page). Already live.
- Partners: free access only; send the section 6.11 inquiry anyway.

### 8.7 Proposed slices (in order)
| Slice | What it does | Needs | Model |
|---|---|---|---|
| R3b | `scripts/enrich-orgs.sh` (a Cloud Run job like `load-registry.sh`) and a live batch city by city, starting with the launch metros | Owner's yes to run the batch | Sonnet |
| L4b | Sitemap index: split register pages into files of at most 50,000 URLs, linked from one index | None (no legal question) | Sonnet |
| R1a+ | Add the link-out cards of 8.4 (skills-based, online, federal, state, nonprofit job boards) to `data/external-links.json` | Counsel's view on items 583 and 584 | Sonnet |
| R1b+ | Let a claimed nonprofit connect the public widget or feed of its own tool (8.2 management tools) | R1b built; items 585 and 586 | Opus to design, Sonnet to build |
| J3 (optional) | Import USAJOBS listings filtered to relevant agencies, behind a switch OFF | Item 587 | Sonnet |
| R3c (optional) | Every.org as an enrichment source | Item 588 (terms read first) | Sonnet |

### 8.8 Provisional legal items (numbers to confirm when entered in `docs/PLAN.md`; questions for Omer Hanegbi or Omri Siri)
- 583: Linking out to the platforms of 8.2 and 8.3 by name and logo-free card: any trademark or terms concern (DoSomething targets minors: link only).
- 584: Linking to job boards whose terms forbid reuse of their material on another website (Work for Good s.5): a plain link without copied content is assumed acceptable; confirm.
- 585: An organization's consent to republish its own listings from a third-party tool: does the tool's terms (Golden, VolunteerLocal, Civic Champs, Track It Forward, Better Impact) let the organization grant it?
- 586: Storing an organization-issued API key (Better Impact, Rosterfy): handling, storage in Secret Manager, revocation.
- 587: USAJOBS: reconcile ToS s.2 (republishing permitted) with the conflicting snippet; attribution wording; no implied endorsement.
- 588: Every.org: non-commercial limit versus the site's business revenue; attribution.
- 589: California AG Registry: Conditions of Use for the CSV downloads (status checks only).

### 8.9 Owner actions (in order)
1. Send the Idealist and Points of Light inquiry (section 6.11), stating free access only.
2. Approve the R3b live enrichment batch (cities and count; the Denver trial took 242 s for 10 rows).
3. Send items 583 to 589 to Omer Hanegbi or Omri Siri.
