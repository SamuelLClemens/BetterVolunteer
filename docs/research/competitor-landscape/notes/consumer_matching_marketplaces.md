# Consumer volunteer discovery and matching marketplaces worldwide (excluding Israel): catalogue for benchmarking Better Volunteer

Research date: 2026-10-25. Method notes for the report writer:
- The shared WebSearch budget was exhausted partway through this task, so several planned lookups (Nextdoor and Meetup volunteering features, UAE and Saudi national platforms, Dobro.rf official statistics, volunteer.gov status, Reddit threads, Google Play ratings) were not completed. They are listed under Gaps.
- WebFetch returns model-generated summaries of pages. Where a primary page could not be opened (HTTP 403, 404, or timeout), the claim is marked "search-snippet-derived" and should be treated as less reliable than a fetched primary page.
- App Store figures were pulled on 2026-10-25 from Apple's public iTunes Search API and customer-review RSS feeds (US storefront unless stated). Review samples are the first feed page only (about 19 to 50 reviews), so themes are indicative, not statistically representative.
- Overlap ratings (high, medium, low) compare each platform with Better Volunteer's feature set (discovery on map and list without an account, volunteer days with ICS export, verified hours, levels and member card, business-funded rewards, public passport profile, endorsements, verifiable record, social features, business teams, registry-verified nonprofits). They are analyst judgements and are labelled as such.

---

## 1. Which platforms help individuals find volunteer opportunities in the USA, and which are active, merged or shut down as of October 2026?

### Takeaway
The US market consolidated in 2025: Idealist merged with VolunteerMatch (organisational merger announced 14 January 2025; platforms fully combined on 8 September 2025, with volunteermatch.org now resolving to Idealist), and Points of Light agreed in June 2025 to hand Engage to Galaxy Digital (completion not confirmed in any source I could open). The remaining large consumer-facing options are free or subsidised (JustServe, Idealist, Engage, Create the Good), while vendor-led apps (Golden, GivePulse) lead on hour logging. No platform examined offers geofenced or QR-verified hours, business-funded rewards, or W3C Verifiable Credentials, although absence is not proven for platforms I could not fully inspect.

### Cited Findings

#### Idealist (including the former VolunteerMatch) - merged, active
- Merger announced 14 January 2025; combined organisation operates as Idealist under founder and Executive Director Ami Dar; announcement claims more than 250,000 organisations connected with over 40 million people (cumulative); Idealist founded 1995, VolunteerMatch founded 1998 - [Idealist announcement](https://www.idealist.org/en/about/idealist-and-volunteermatch-announce-merger)
- Platform integration completed 8 September 2025; users entering volunteermatch.org reach the shared Idealist platform; accounts of volunteers who logged in during 2022 or later (or held an active alert) and organisations that posted in 2017 or later were migrated; active VolunteerMatch Pro memberships converted to Idealist memberships - [Idealist merger FAQ](https://www.idealist.org/en/about/merger-faq); [Idealist "now one platform"](https://www.idealist.org/en/about/volunteermatch-and-idealist-are-now-one-platform)
- Legal structure: Impact Online, Inc. (d/b/a VolunteerMatch) merged into Ideamatch, Inc., a Delaware nonprofit whose sole member is Idealist.org, Inc. - search-snippet-derived from [NonProfit Pro](https://nonprofitpro.com/article/idealist-and-volunteermatch-announce-merger)
- Financials (2023 Form 990, per trade press): Idealist revenue $6 million, expenses $8.2 million, assets $10 million; VolunteerMatch revenue $1.23 million, expenses $1.1 million, assets $498,549 - [NonProfit Times, 14 Jan 2025](https://thenonprofittimes.com/npt_articles/idealist-and-volunteermatch-in-merger-agreement/); contradicted in part by search-snippet-derived Chronicle of Philanthropy figures of $2.9 million VolunteerMatch revenue and $2 million assets - [Chronicle of Philanthropy](https://www.philanthropy.com/news/job-site-idealist-and-volunteermatch-are-joining-forces/) (the years or metrics likely differ; unresolved)
- Scale claims are inconsistent across Idealist pages: 100,000+ unique ways to volunteer across 56 cause areas and listings reaching 2 million+ people - [Idealist VolunteerMatch page](https://www.idealist.org/volunteermatch); 99,000 opportunities imported in the merger but 70,000+ in the current database, 71,000 organisation profiles migrated, 2.4 million users in the Idealist community, 200 corporate clients, 20 channel partners - [Idealist 2025 impact report](https://www.idealist.org/en/insights/2025-impact-report); merged platform averages 1.3 million visits per month, double either site alone - [Idealist merger FAQ](https://www.idealist.org/en/about/merger-faq)
- Organisation count differs by page: 150,000+ (About), 200,000+ (footer), 250,000+ (merger release) - [Idealist announcement](https://www.idealist.org/en/about/idealist-and-volunteermatch-announce-merger)
- Languages: English and Spanish only; the impact report names no mobile apps; the only Idealist iOS app found is "Idealist Job Search" (job-focused), rated 2.54 from 26 ratings (US), last updated 2026-02-23 - [Impact report](https://www.idealist.org/en/insights/2025-impact-report); [Apple iTunes Search API](https://itunes.apple.com/search?term=idealist&entity=software&country=us&limit=5)
- Volunteer features: keyword, skill or interest search; radius filter (5 to 100 miles or entire country); virtual and onsite roles; "Done in a Day" filter; Idealist Days monthly days of action; organisations can post a free volunteer opportunity; the page does not state whether an account is needed to browse (search UI is public) - [Idealist VolunteerMatch page](https://www.idealist.org/volunteermatch)
- Business model: free listings for organisations; paid Idealist Annual Membership (pricing not disclosed; benefits include priority support, discounted listing promotion, donate button); B2B API, search widget, Volunteer Engagement Pages, CSR partners (200 corporate clients, 20 channel partners); no volunteer-side fees stated - [Idealist merger FAQ](https://www.idealist.org/en/about/merger-faq); [Impact report](https://www.idealist.org/en/insights/2025-impact-report)
- 2026 development: a $220,000 grant from the Andrew Carnegie Foundation for Volunteering and Community Service to support volunteer recruitment and retention; Ami Dar says first initiatives will be unveiled "over the course of the next year"; the page shows no release date (a search snippet suggests 8 September 2026 but the year was unconfirmed) - [Idealist grant page](https://www.idealist.org/en/about/idealist-awarded-220000-from-the-andrew-carnegie-foundation); [3BL Media copy](https://www.3blmedia.com/news/idealist-awarded-220000-andrew-carnegie-foundation-volunteering-and-community-service)
- Hour logging, hour verification, gamification, rewards, public profiles, endorsements, certificates: not mentioned in any fetched Idealist page (not proven absent).
- Overlap with Better Volunteer: HIGH on core opportunity discovery, US coverage and the nonprofit side; LOW on verification, rewards and social layers; no native app; English and Spanish only.

#### VolunteerMatch (legacy brand) - merged into Idealist 2025
- See Idealist above; legacy review signal is negligible: Trustpilot shows one review (1 star, 8 August 2024, complaining about advertising fees) and the profile is unclaimed - [Trustpilot](https://www.trustpilot.com/review/volunteermatch.org). Capterra reportedly shows 4.6 from 7 reviews (page updated 9 January 2026; search-snippet-derived, page returned HTTP 403) - [Capterra](https://www.capterra.com/p/168325/YourMatch/reviews/)

#### Points of Light Engage (including the former All for Good) - active, ownership transition announced
- Engage launched January 2021 building on All for Good (2008); at launch it listed 300,000 opportunities from 70,000 organisations aggregated from 40+ partner platforms - search-snippet-derived from [Points of Light page](https://www.pointsoflight.org/?p=40304)
- 6 June 2025 announcement: Galaxy Digital to acquire Engage, assume operations and clients; Points of Light retains data access for research and a white-label version at engage.pointsoflight.org; completion expected "later in summer 2025" - search-snippet-derived from [Points of Light release](https://www.pointsoflight.org/?p=69630) (the page returned HTTP 404 when fetched directly)
- As of 25 October 2026 engage.pointsoflight.org still presents as a Points of Light platform ("World's Largest Digital Volunteer Network"), English only, with "hundreds of thousands" of opportunities and no mention of Galaxy Digital - [Engage](https://engage.pointsoflight.org)
- allforgood.org issues an HTTP 302 redirect to engage.pointsoflight.org - [allforgood.org](https://www.allforgood.org)
- Galaxy Digital's site banner states "Get Connected by Galaxy Digital is now part of Better Impact!" and lists HandsOn Connect among its products; it does not mention Engage; G2 rating shown as 4.5 (146 reviews) in one place and 4.2 in another - [Galaxy Digital](https://www.galaxydigital.com/)
- Points of Light National Volunteer Strategy (AP, 18 June 2026): first phase of a $100 million plan to double US volunteers to 150 million by 2035; 28% of the US population gave time in 2023; the article does not mention Engage - [WTOP/AP](https://wtop.com/national/2026/06/points-of-light-to-unveil-new-strategy-that-it-hopes-will-ignite-a-volunteerism-boom/)
- Overlap: MEDIUM - pure discovery aggregator, English only, no verification or rewards, transition status unclear.

#### JustServe - active, free, faith-sponsored
- Owner: The Church of Jesus Christ of Latter-day Saints; launched February 2012; 17 countries and territories (US, Canada, Mexico, Puerto Rico, Argentina, Chile, UK, Ireland, Spain, Portugal, France, Hungary, Germany, Austria, Switzerland, Australia, New Zealand); free for volunteers and organisations; iOS and Android app - [JustServe About](https://www.justserve.org/content/about)
- Scale: 1 million+ registered users (milestone in 2025), 20,000+ organisations, about 15,000 active opportunities at any time, about 30,000 new projects per year, 185,000+ projects since 2012 - [JustServe About](https://www.justserve.org/content/about)
- America250 page (2026): 1,980,842 hours volunteered through JustServe for America250; users can record formal or informal volunteer hours; service clubs; JustServe City; partnership with the America Gives initiative; check-in and certificates not mentioned - [JustServe America250](https://www.justserve.org/content/america-250?lang=eng)
- iOS: 4.57 from 237 ratings (US), updated 2026-10-19, app languages English, French, German, Hungarian, Portuguese, Spanish (no Hebrew, Arabic or Russian) - [Apple iTunes Search API](https://itunes.apple.com/search?term=justserve&entity=software&country=us&limit=5)
- Overlap: HIGH - free consumer app with location discovery, self-reported hour recording, clubs and city recognition; lacks verification, rewards and profile or credential layers in the sources seen; users request a map view and saved opportunities (see Question 4).

#### Golden - active, vendor-led, with consumer app
- Founded 2015; "50,000+ organizations"; plans: Free ($0, unlimited volunteers, up to five admins), Professional ($100 per month billed annually, $110 monthly), Enterprise (custom); iOS and Android apps let volunteers track hours, impact, feedback; "Credentials" and background screening features exist but are not explained for individuals - [Golden](https://www.goldenvolunteer.com)
- Press: #1 in Social Good on Fast Company's 2026 Most Innovative list (25 March 2026); Fortune Change the World recognition (24 September 2025); $500 million software-licensing grant commitment in 2025; CEO Sam Fankuchen; Los Angeles dateline; positions itself as volunteer management software and AI that converts volunteers into donors - [Golden press release](https://goldenvolunteer.com/?p=2690)
- Golden acquired IVolunteerNow on 18 September 2025 (terms undisclosed; the company's product and user base are not described in the source) - [Golden announcement](https://goldenvolunteer.com/?p=2345)
- iOS app "Golden: Volunteer Portal" (seller "1 Inc."): 4.55 from 1,144 ratings, last updated 2025-07-09 (about 15 months stale), English only, released 2015-12-04 - [Apple iTunes Search API](https://itunes.apple.com/search?term=golden%20volunteer&entity=software&country=us&limit=5)
- Overlap: MEDIUM - consumer app with discovery and hour tracking but positioning is B2B software; well funded and recognised, so a potential fast follower.

#### GivePulse - active, campus-centred
- iOS app by GivePulse, Inc.: 3.23 from 35 ratings, updated 2026-09-28 - [Apple iTunes Search API](https://itunes.apple.com/search?term=volunteer%20opportunities&entity=software&country=us&limit=25)
- Used by universities as the system of record for service hours; a designated verifier (typically the opportunity organiser or a community partner affiliate) confirms hours - search-snippet-derived from [University of Oklahoma](https://www.ou.edu/insideou/articles/2023/september/new-online-platform-provides-ou-community-with-volunteer-opportunities) and [American University](https://american.edu/student-affairs/volunteer/givepulse-partners.cfm)
- Overlap: MEDIUM - closest existing precedent for coordinator-verified hours; no GPS or QR verification evidenced; ownership and user totals not found.

#### Create the Good (AARP) - active
- Operated by AARP; 7,000+ opportunities and 200,000+ people joined (page undated); search by schedule and interests; DIY project guides; organisations can post projects; no app or cost stated - [Create the Good About](https://createthegood.aarp.org/about/)
- Overlap: LOW - age-50+ audience, small catalogue, no verification layer in evidence.

#### Taproot Plus (Taproot Foundation) and Catchafire - active, skills-based
- Taproot Plus: "our pro bono marketplace"; volunteer sign-up free; 35,000+ nonprofits served, 150,000+ pro bono community members, $350M+ services delivered; no dedicated app mentioned - [Taproot Plus](https://taprootplus.org/volunteers); an older or alternate page snippet cites 19,000 organisations and 1.9M+ hours (conflicting figures; unresolved) - [Taproot Plus page](https://taprootplus.org/taproot-plus)
- Catchafire: founded 21 April 2009, New York, founder Rachael Chong, B Corp - [Wikipedia](https://en.wikipedia.org/wiki/Catchafire); claims $326M+ nonprofit value, 1.6M+ volunteer hours, 15K+ nonprofits; nonprofits request membership via a waitlist; funder-cohort model; no app mentioned - [Catchafire](https://www.catchafire.org/)
- Catchafire pricing (nonprofits pay a fee to post projects, professionals free) comes from an undated trade article that also references a merger with EIA - search-snippet-derived from [Dallas Innovates](https://dallasinnovates.com/executives-in-action-goes-digital-with-volunteer-matchmaking); no acquisition or shutdown of Catchafire found
- Overlap: LOW for both - professionals and capacity-building, no local or in-person discovery.

#### DoSomething.org - active, youth campaigns
- Network of 5 million+ young people aged 13 to 25 - [World Economic Forum](https://www.weforum.org/organizations/dosomething-org/); 5.5 million members and 250+ campaigns a year - [Luminate](https://luminategroup.com/posts/news/engaging-young-people-in-civic-action-why-we-invested-dosomethingorg) (both search-snippet-derived; figures vary across sources, with Idealist and GuideStar citing 1 to 2 million)
- Overlap: LOW - campaign-based action rather than local opportunity listings.

#### Federal and institutional portals
- AmeriCorps: in April 2025 most staff were placed on administrative leave and many grants terminated; sources do not confirm a shutdown - [Bloomberg](https://www.bloomberg.com/news/articles/2025-04-17/trump-shuts-down-volunteer-agency-in-latest-doge-takeover); [Wisconsin DOJ](https://www.wisdoj.gov/PressReleases/4.29.25_AmeriCorps.pdf); AP also lists "2025: federal government cuts AmeriCorps" - [WTOP/AP](https://wtop.com/national/2026/06/points-of-light-to-unveil-new-strategy-that-it-hopes-will-ignite-a-volunteerism-boom/)
- volunteer.gov: when fetched on 25 October 2026 the page rendered only a loading indicator and "CSS Error"; status could not be determined - [volunteer.gov](https://www.volunteer.gov)
- United Way: routes individuals to local United Ways, no national app or search; "1.4 million people volunteering with United Way around the world" - [United Way](https://www.unitedway.org/volunteer)
- Habitat for Humanity: affiliate-by-affiliate sign-up via ZIP search; 827,607 volunteers "in the prior year" (year unstated); no app or hour tracking mentioned - [Habitat](https://www.habitat.org/volunteer)
- Red Cross portal: not retrievable (HTTP 403).
- Overlap: LOW for all (single-organisation or routing pages).

#### Other US consumer and quasi-consumer apps (App Store snapshot, US storefront, 25 October 2026)
| App | Seller | Rating (count) | Last updated | Note |
|---|---|---|---|---|
| POINT - Volunteer near you | One Life | 4.02 (88) | 2026-10-22 | Consumer discovery app; see reviews in Question 4 |
| Volunteer Connection | Digital Cheetah Solutions | 4.66 (3,274) | 2026-10-23 | Appears to be a volunteer-management client app |
| Helper Helper | Helper Helper, L.L.C. | 4.77 (2,460) | 2026-07-07 | School and classroom sign-ups |
| USO Volunteer Community | United Service Organizations | 4.79 (2,058) | 2025-11-15 | Single-organisation |
| VOMO | Volunteer Mobilization, LLC | 3.13 (71) | 2025-11-03 | |
| Volunteer Time Tracking | OurVolts, LLC | 4.56 (1,077) | 2026-08-14 | Individual hour log |
| Voluntime - Hour Logs | Ashvin Mittal | 4.73 (839) | 2023-06-06 | Individual hour log, stale |
| Bloomerang Volunteer | Bloomerang, LLC | 1.86 (22) | 2026-07-08 | B2B tool client |
| Volunteero | Volunteero Ltd | 4.67 (3) US; 4.45 (53) UK | 2026-10-18 | Small UK-origin app |

Sources: [iTunes API "golden volunteer"](https://itunes.apple.com/search?term=golden%20volunteer&entity=software&country=us&limit=5); [iTunes API "volunteer opportunities"](https://itunes.apple.com/search?term=volunteer%20opportunities&entity=software&country=us&limit=25); [iTunes API "volunteer hours tracker"](https://itunes.apple.com/search?term=volunteer%20hours%20tracker&entity=software&country=us&limit=25); [iTunes API UK "doit volunteering"](https://itunes.apple.com/search?term=doit%20volunteering&entity=software&country=gb&limit=5)
- Meetup (Meetup LLC) iOS 4.72 from 272,677 ratings, languages include Russian and Spanish but not Hebrew or Arabic; no volunteer-specific feature was verified - [iTunes API "volunteermatch"](https://itunes.apple.com/search?term=volunteermatch&entity=software&country=us&limit=5)
- Overlap: POINT is HIGH on consumer discovery plus social and hour tracking (small scale); hour-tracker apps are MEDIUM on the hours feature only; the rest LOW.

### Inferences
- The Idealist plus VolunteerMatch combination removed the only independent national two-sided volunteer marketplace in the US, leaving a single nonprofit operator with modest finances (about $6 million revenue pre-merger) and no native volunteer app; this is an inference from the figures above, not a statement in any source.
- Engage's long-run role as a discovery aggregator appears to be shrinking in strategic importance for Points of Light, whose 2026 strategy focuses on infrastructure and standards; inferred from the AP summary, which does not mention Engage.
- Golden's funding, awards and acquisition activity make it the most likely US vendor to move down-market into consumer features; speculative.
- No source reviewed shows geofenced, QR or Verifiable-Credential hour verification at a US consumer marketplace; coordinator sign-off (GivePulse) and self-reporting (JustServe) are the norms seen.

### Gaps
- volunteer.gov status unknown (page failed to render); AmeriCorps-run discovery status unconfirmed.
- Whether Galaxy Digital completed the Engage acquisition could not be confirmed; the primary Points of Light release was not retrievable.
- Nextdoor and Meetup volunteering features: no evidence gathered (search budget exhausted).
- Red Cross and Habitat portals and apps: Red Cross page blocked; Habitat page lists no app.
- Catchafire and Idealist pricing pages, Google Play ratings, GivePulse ownership and user totals, DoSomething primary data: not retrieved.
- Idealist's exact date for the Carnegie grant release is unverified.

---

## 2. Which comparable platforms operate in other major markets and in global or virtual micro-volunteering?

### Takeaway
Outside the US, the strongest consumer marketplaces are state-run or foundation-run and free: JeVeuxAider.gouv.fr (France, 840,000 registered volunteers), MY Bharat (India, more than 3 crore registered youth), Doit (UK, 1 million accounts), Hacesfalta (Spain, 1.3 million users) and Zooniverse and Be My Eyes for virtual micro-volunteering at multi-million scale. Reach Volunteering (UK) announced closure on 1 September 2026 and then appears to have reversed it; sources conflict.

### Cited Findings

#### United Kingdom
- Doit (doit.life): "joint enterprise between Doit Life and the Doit Foundation"; free for the public and charities; volunteers sign up at app.doit.life - [Doit About](https://doit.life/about); 1 million user accounts and 60,000 non-profits supported; no hour logging, badges or map mentioned on the page - [Doit](https://doit.life/)
- Doit unverified scale claims from a council page: 1 million+ opportunities, about 50,000 organisations, 200,000 people a month; postcode search is the main entry point - search-snippet-derived from [Stockport Council](https://www.stockport.gov.uk/do-it-volunteering)
- Reach Volunteering (skilled volunteers and trustees, founded 1979): announced a 12-week managed closure from 1 September 2026 with full cessation by 30 November 2026; cited about half of income from TrusteeWorks and charges to larger organisations; needed about £200,000 a year for two years - [Reach FAQs](https://reachvolunteering.org.uk/closurefaqs); [Civil Society, 1 Sep 2026](https://www.civilsociety.co.uk/news/reach-volunteering-to-shut-after-almost-half-a-century.html); [OCVA response, 8 Sep 2026](https://ocva.org.uk/2026/09/08/ocvas-response-to-reach-volunteering-closing/) (search-snippet-derived)
- Conflict: the Reach homepage and closure page fetched on 25 October 2026 say the Board reversed the closure "with immediate effect", that nine funders (including City Bridge Foundation, Clothworkers, Henry Smith Foundation, Lloyds Bank Foundation, Greater London Authority and People's Postcode Lottery) pledged funding to the end of 2028, and that the platform stays open; the reversal date is not stated - [Reach homepage](https://reachvolunteering.org.uk/); [Reach closure page](https://reachvolunteering.org.uk/closure). The FAQ page and trade press still describe closure and may be stale.
- Reach 2025 figures: 5,996 people placed, £60 million of expertise, 16,000+ volunteers signed up; applicants need three years of professional experience and UK residence - [Reach homepage](https://reachvolunteering.org.uk/); 2024 income £489,000 - [Civil Society](https://www.civilsociety.co.uk/news/reach-volunteering-to-shut-after-almost-half-a-century.html)
- TeamKinetic (B2B volunteer management software) and DutySheet publish per-charity volunteer apps with weak ratings, for example Barnardo's Volunteering 3.14 (7 ratings) and Canal & River Trust Volunteers 1.77 (13), UK storefront - [iTunes API UK](https://itunes.apple.com/search?term=doit%20volunteering&entity=software&country=gb&limit=5); TeamKinetic's own app "Volunteer with TeamKinetic" has 1 rating - [iTunes API "volunteer opportunities"](https://itunes.apple.com/search?term=volunteer%20opportunities&entity=software&country=us&limit=25)
- Overlap: Doit MEDIUM (free postcode discovery, large scale, no verification or rewards evidenced); Reach LOW (skilled and trustee roles); TeamKinetic LOW (B2B).

#### European Union and member states
- European Solidarity Corps: volunteering open to ages 18 to 30 (humanitarian aid volunteering up to 35); young people register on a portal and communicate with funded organisations that receive grants via calls; website in 29 languages; participant numbers not on that page - [EU Youth Portal](https://youth.europa.eu/solidarity_en); more than 150,000 participants since 2016 - [EEAS](https://www.eeas.europa.eu/delegations/t%C3%BCrkiye/european-solidarity-corps-benefit-increased-budget-%E2%82%AC1753-million-2026_en)
- 2026 budget: €175.3 million per EEAS and others; FASI cites over €129 million for the call itself (programme versus call allocation unclear); call published 14 or 17 November 2025 - [EEAS](https://www.eeas.europa.eu/delegations/t%C3%BCrkiye/european-solidarity-corps-benefit-increased-budget-%E2%82%AC1753-million-2026_en); [FASI](https://fasi.eu/en/articles/news/29372-call-for-applications-for-the-european-solidarity-corps-2026-european-funds-for-volunteering.html); [EACEA](https://www.eacea.ec.europa.eu/news-events/news/launch-2026-european-solidarity-corps-call-proposals-and-programme-guide-2025-11-17_en)
- France, JeVeuxAider.gouv.fr: created from the 2020 health emergency; official page counts 840,000 registered volunteers, 17,700 associations, 2,200 local authorities, 1,100 public and private organisations - search-snippet-derived from [JeVeuxAider impact page](https://www.jeveuxaider.gouv.fr/engagement/mesure-dimpact/) (HTTP 403 on direct fetch); a HelloAsso article citing the 2025 impact measure reports 5 million+ hours given in 2025, 860 people volunteering per day on average, 30,000+ missions at any time - [HelloAsso](https://www.helloasso.com/blog/?p=53550); March 2025 benchmark of 680,000 volunteers, 20,000 missions, 17,000+ organisations - [info.gouv.fr](https://www.info.gouv.fr/actualite/jeveuxaider-gouv-fr-fete-ses-cinq-ans). The operating ministry was not verified.
- Overlap: JeVeuxAider MEDIUM (national free mission discovery with hours statistics; no gamification, rewards or credentials evidenced).
- Spain, Hacesfalta.org (Fundación Hazloposible): 9,000+ organisations, 1.3 million+ users, 9.7 million+ user-to-NGO connections, WhatsApp-based matching that proposes three activities, Spanish only, no app mentioned, registration needed to apply - [Hacesfalta](https://www.hacesfalta.org/); the Plataforma del Voluntariado de España coordinates 78 organisations (search-snippet-derived) - [PVE memoria](https://plataformavoluntariado.org/wp-content/uploads/2022/06/20220411-memoria.pdf)
- Overlap: Hacesfalta MEDIUM (discovery plus WhatsApp matching; Spanish only).
- Germany: no single official national portal was established; results include a Dresden portal launched with the "Ehrentag" on 23 May 2026, ehrenamtssuche.de, an Aktion Mensch volunteer database, the Caritas portal (2021 source) and the Munich app letsact (about 3,000 placements, undated) - search-snippet-derived from [Dresden](https://www.dresden.de/de/leben/gesellschaft/buergerschaftliches_engagement.php); [Caritas](https://www.caritas.de/pressemitteilungen/ueber-2.000-aufgaben-warten-auf-freiwillige/2097999); [Ihre-Vorsorge](https://www.ihre-vorsorge.de/soziales/nachrichten/app-fuers-ehrenamt-bringt-helfer-und-vereine-zusammen). Overlap: LOW (fragmented).

#### Canada
- Volunteer Canada: site offers a Volunteer Centre Directory and virtual-opportunity pages, English and French, and a National Volunteer Strategy survey; it describes no national matching platform - [Volunteer Canada](https://volunteer.ca/)
- Volunteer Connector (govolunteer.ca): run by Propellus (Volunteer Calgary); free posting for nonprofits with a paid tier adding scheduling - search-snippet-derived from [GoVolunteer FAQ](https://govolunteer.ca/faq) (direct fetch returned 404; a blog post titled "GoVolunteer heads into a new chapter" at thevantagepoint.ca also returned 404, so any recent change is unverified)
- SPARK Ontario: free bilingual platform launched in 2020 with a $100,000 provincial investment; current status not verified - [Johnson Township](https://johnsontownship.ca/2020/04/spark-ontario-connects-volunteers-to-your-organization)
- Overlap: LOW (regional, B2B-leaning, status unclear).

#### Australia and New Zealand
- GoVolunteer: an initiative of Volunteering Australia in partnership with SEEK and Boston Consulting Group; national database fed by volunteer-involving organisations and state volunteer centres; one-off, short-term and long-term roles; filter by interest, availability and location; helpdesk run by Volunteering WA - search-snippet-derived from [GoVolunteer Support](https://govolunteer.com.au/Support) (direct fetch HTTP 403)
- Volunteering Australia lists International Volunteer Year 2026 as a current campaign - [Volunteering Australia](https://www.volunteeringaustralia.org/get-involved/nvw/looking-to-volunteer)
- Overlap: LOW (comparable discovery, but no scale, app or verification data found; rating is provisional).

#### India
- MY Bharat (Government of India youth platform, launched 2023): more than 3 crore registered youth (September 2026), 2.46 crore by August 2026 - [All India Radio](https://newsonair.gov.in/my-bharat-platform-crosses-3-crore-registered-youth-since-its-launch-in-2023/); 10.93 lakh youth applied across 1.93 lakh "Volunteer for Bharat" programmes, 29,512 partner organisations, target of 5 crore registrations by March 2027 - search-snippet-derived from [Kashmir Life](https://kashmirlife.net/2-05-crore-youth-registered-on-my-bharat-in-two-years-goi-415321/)
- MY Bharat iOS app (Digital India Corporation): 4.50 from 10 ratings, updated 2026-10-15, English only - [Apple iTunes Search API India](https://itunes.apple.com/search?term=my%20bharat&entity=software&country=in&limit=5)
- iVolunteer (Mitra Technology Foundation, New Delhi): about 10,000 volunteers annually, 350+ NGOs across 20 states, centres in seven cities, commitments from 2 hours to 2 years - [Benevity profile](https://causes.benevity.org/causes/356-5833016853041_e960?lang=en); website shows opportunity search, programmes and fellowships, "Powered By" HandsOn Connect, English only, copyright 2023, no app mentioned - [iVolunteer](https://www.ivolunteer.in/)
- Overlap: MY Bharat MEDIUM (government-scale youth volunteering with an app; Hindi not offered in the app listing); iVolunteer LOW.

#### Latin America
- Atados (Brazil): founded 2012 by University of São Paulo students, headquartered in São Paulo; self-described 195,000+ volunteers and 3,300 NGOs (undated), with a free vacancies platform plus paid corporate projects - [Idealist profile](https://www.idealist.org/en/nonprofit/7e9406a6b7e643b1a628265d77103ea9-atados-sao-paulo); [Catraca Livre](https://catracalivre.com.br/cidadania/rede-social-atados-alavanca-oportunidades-de-trabalho-voluntario/) (search-snippet-derived). No Atados app was found in the Brazilian App Store search (zero results for "atados") - [Apple iTunes Search API Brazil](https://itunes.apple.com/search?term=atados&entity=software&country=br&limit=5)
- Brazilian App Store results for "voluntariado" show mostly single-institution apps with 0 to 10 ratings; the larger apps are paid travel-volunteering exchanges (Worldpackers 4.92 from 10,278 ratings; Workaway 4.87 from 262) - [Apple iTunes Search API Brazil](https://itunes.apple.com/search?term=voluntariado&entity=software&country=br&limit=10)
- Overlap: Atados MEDIUM (consumer plus corporate model, Portuguese market); travel exchanges LOW.

#### Russia, China and Arabic-speaking markets (relevant to Better Volunteer's language set)
- Dobro.rf (Добро.рф) iOS app (seller listed as "AVTS, OBEDINENIE"): 4.03 from 1,701 ratings, Russian only, updated 2026-09-08; official statistics could not be retrieved (site returned HTTP 403) - [Apple iTunes Search API Russia](https://itunes.apple.com/search?term=%D0%B4%D0%BE%D0%B1%D1%80%D0%BE%20%D1%80%D1%84%20%D0%B2%D0%BE%D0%BB%D0%BE%D0%BD%D1%82%D0%B5%D1%80&entity=software&country=ru&limit=5)
- Zhiyuanhui (志愿汇, Zhongqing Yixin (Hangzhou) Technology): iOS rating 1.33 from 4,468 ratings, updated 2026-10-21, languages Arabic, English, Chinese; separate organiser app rated 1.94 from 34 ratings - [Apple iTunes Search API China](https://itunes.apple.com/search?term=%E5%BF%97%E6%84%BF%E6%B1%87&entity=software&country=cn&limit=5)
- Saudi Arabia: the only volunteering app located was the Ministry of Health's "التطوع الصحي" (1.84 from 340 ratings, Arabic and English, last updated 2024-04-25); the national volunteer platform's domain could not be resolved and no UAE platform was examined - [Apple iTunes Search API Saudi Arabia](https://itunes.apple.com/search?term=%D8%A7%D9%84%D9%85%D9%86%D8%B5%D8%A9%20%D8%A7%D9%84%D9%88%D8%B7%D9%86%D9%8A%D8%A9%20%D9%84%D9%84%D8%B9%D9%85%D9%84%20%D8%A7%D9%84%D8%AA%D8%B7%D9%88%D8%B9%D9%8A&entity=software&country=sa&limit=5)
- Overlap: Dobro.rf and Zhiyuanhui MEDIUM (national-scale discovery with hour records tied to institutions; limited data).

#### Global and virtual micro-volunteering
- Be My Eyes: 12 March 2026 press release reports 1 million+ blind or low-vision users and 10 million+ volunteers across 150+ countries and 180+ languages; free to users; B2B Service Directory with brand customer-support teams; new Be My Eyes Foundation; AI tools - [Be My Eyes](https://www.bemyeyes.com/news/be-my-eyes-reaches-1-million-blind-and-low-vision-users-and-10-million-volunteers/); iOS 4.78 from 11,371 ratings, seller Be My Eyes ApS, app languages include Hebrew, Arabic, Russian and Spanish - [Apple iTunes Search API](https://itunes.apple.com/search?term=be%20my%20eyes&entity=software&country=us&limit=3). Overlap: LOW (on-demand video help; no hours or locations).
- Zooniverse: one billion classifications reached 29 June 2026; 3 million+ participants across 160 countries since 2007; about 60 to 70 active projects at a time - [Adler Planetarium](https://www.adlerplanetarium.org/news/one-billion-volunteer-contributions-zooniverse/); over 10 million classifications in April 2026 - [Zooniverse Daily](https://daily.zooniverse.org/2026/04/30/10-million-classifications-for-citizen-science-month/); volunteers can generate an official certificate verifying their effort - [Zooniverse About](https://www.zooniverse.org/about). Overlap: LOW (but a precedent for an effort certificate).
- UN Volunteers Online Volunteering: record 10,000 online volunteers in 2024 (UNDP statement) - [UNDP](https://www.undp.org/speeches/statement-undp-administrator-international-volunteer-day-2024); a pool of 500,000+ people (undated UNV article) - [UNV](https://www.unv.org/fr/node/2558); official 2026 figures not found; UNV pages returned HTTP 403 on direct fetch. Overlap: LOW.

### Inferences
- National-scale platforms outside the US are government or foundation funded and free, which implies a price anchor of zero for volunteers and limited willingness to pay on the consumer side; the commercial lever remains sponsors and business partners.
- The Reach episode (closure announced, funding rescued within weeks) illustrates fragile grant-funded matching infrastructure; this supports the value of Better Volunteer's business-sponsorship revenue model, but is an inference.
- Language coverage for Hebrew and Arabic is rare in the platforms reviewed; only Be My Eyes (app) and Zhiyuanhui (Arabic) listed Arabic, and only Be My Eyes listed Hebrew.

### Gaps
- Reversal date and funding details for Reach not confirmed; third-party coverage conflicts with Reach's own site.
- Official statistics for Dobro.rf, Saudi national platform, UAE platform, Chinese national volunteer system, and iVolunteer (current numbers) not retrieved.
- Latin America beyond Brazil and Spain (Mexico, Argentina, Chile, Colombia), Japan, Korea, Seek Volunteer history, NCVO: not researched.
- No German national portal or Ehrenamtskarte-style reward cards were verified.
- Google Play ratings were not collected for any platform.

---

## 3. For each platform: owner, HQ, launch year, markets, languages, app, scale, business model, and the feature set (hours, verification, gamification, rewards, profiles, endorsements, credentials, social, map, accessibility)?

### Takeaway
Across the 20 platforms in the matrix below, the common feature set is free opportunity discovery plus basic sign-up. Self-reported or coordinator-verified hours (JustServe, GivePulse, Golden, Zhiyuanhui) are the only verification evidenced; none of the sources reviewed describes geofenced check-in, rotating QR codes, 30-level gamification, business-funded rewards or W3C Verifiable Credentials. These are statements about what the sources mention, not proof of absence.

### Cited Findings

Comparison matrix (entries are limited to what the cited pages state; "n/s" means not stated in the page retrieved):

| Platform | Owner / HQ / launch | Languages | Native app | Scale (dated) | Model | Hours | Verification | Other features | Overlap |
|---|---|---|---|---|---|---|---|---|---|
| Idealist (with VolunteerMatch) | Idealist.org, Inc.; Idealist 1995, VolunteerMatch 1998; HQ n/s | en, es | None found (job app only, 2.54) | 100,000+ ways to volunteer; 2.4M user community (2025) | Free listings; paid membership; B2B API and CSR | n/s | n/s | Idealist Days, Done in a Day filter | High |
| Points of Light Engage | Points of Light; Galaxy Digital deal announced June 2025; 2021 | en | n/s | "Hundreds of thousands" of opportunities | Free aggregator; white-label | n/s | n/s | Aggregation from partners | Medium |
| JustServe | LDS Church; Feb 2012; 17 countries | App: en, fr, de, hu, pt, es | iOS and Android, 4.57 (237) | 1M+ users, 15,000 active opportunities (2025) | Free, church-funded | Self-recorded formal and informal | n/s | Clubs, JustServe City, awards | High |
| Golden | 1 Inc.; Los Angeles dateline; 2015 | en (app) | iOS and Android, 4.55 (1,144) | 50,000+ organisations | Free tier; $100 or $110 per month; enterprise | Track hours in app | Credentials and screening (details n/s) | Background checks, waivers | Medium |
| GivePulse | GivePulse, Inc.; HQ n/s | n/s | iOS, 3.23 (35) | n/s | n/s | Logged by volunteer | Verifier confirms | Impact reporting | Medium |
| POINT | One Life; 2018 | en | iOS, 4.02 (88) | n/s | n/s | Used for school service hours (reviews) | n/s | Groups, cause filters, background-check reuse | High |
| Create the Good | AARP | en | None mentioned | 7,000+ opportunities; 200,000+ members | Free (cost n/s) | n/s | n/s | Project guides | Low |
| Catchafire | NYC; 2009; B Corp | n/s | None mentioned | 15K+ nonprofits; 1.6M+ hours | Nonprofit and funder fees | n/s | n/s | Skills-based | Low |
| Taproot Plus | Taproot Foundation | n/s | None | 35,000+ nonprofits; 150,000+ members | Free sign-up | n/s | n/s | Sessions, projects | Low |
| Doit | Doit Life and Doit Foundation (UK) | n/s | Link to app.doit.life (type n/s) | 1M accounts; 60,000 non-profits | Free to public and charities | n/s | n/s | n/s | Medium |
| Reach Volunteering | UK charity, 1979 | en | n/s | 5,996 placed (2025) | Grants plus charges to larger charities | n/s | n/s | Trustee matching | Low |
| JeVeuxAider.gouv.fr | gouv.fr domain (operating ministry not verified), 2020 | fr | n/s | 840,000 registered; 5M+ hours (2025) | Public | Platform-level hours reported | n/s | Summer action tours | Medium |
| Hacesfalta | Fundación Hazloposible; about 2000 (inferred from "26 years") | es | None mentioned | 1.3M users; 9,000+ NGOs | n/s | n/s | n/s | WhatsApp matching, forum | Medium |
| European Solidarity Corps | European Union; 2016 | 29 site languages | Portal | 150,000+ participants since 2016 | EU grants to organisations | n/s | n/s | Ages 18 to 30 | Low |
| MY Bharat | Government of India; 2023 | en (app) | iOS, 4.50 (10) | 3 crore+ registered (Sept 2026) | Public | n/s | n/s | Experiential learning | Medium |
| Atados | Brazil; 2012 | pt (assumed from market; n/s) | None found | 195,000+ volunteers (undated) | Free listings plus corporate projects | n/s | n/s | n/s | Medium |
| Dobro.rf | Seller "AVTS, OBEDINENIE" | ru | iOS, 4.03 (1,701) | n/s | n/s | n/s | n/s | n/s | Medium |
| Zhiyuanhui | Zhongqing Yixin (Hangzhou) | zh, en, ar (app) | iOS, 1.33 (4,468) | n/s | Ads (per reviews) | Recorded; discrepancies reported | n/s | School credit use | Medium |
| Be My Eyes | Be My Eyes ApS; 2014 (App Store release date) | App incl. he, ar, ru, es; 180+ volunteer languages | iOS, 4.78 (11,371) | 10M+ volunteers, 1M+ users (Mar 2026) | Free to users; B2B directory | n/a | n/a | Live video help | Low |
| Zooniverse | Adler Planetarium, University of Minnesota, University of Oxford | n/s | Web | 3M+ participants; 1 billion classifications | Academic | Classifications | Certificate of effort | Citizen science | Low |

Sources for the matrix are the per-platform citations in Questions 1 and 2, plus: [POINT reviews RSS](https://itunes.apple.com/us/rss/customerreviews/id=1173737657/sortby=mostrecent/json); [iTunes API POINT listing](https://itunes.apple.com/search?term=golden%20volunteer&entity=software&country=us&limit=5). POINT launch (2018) is the App Store release date of 10 April 2018 - [iTunes API "volunteer opportunities"](https://itunes.apple.com/search?term=volunteer%20opportunities&entity=software&country=us&limit=25); Zooniverse partner logos listed on [Zooniverse About](https://www.zooniverse.org/about) (roles not stated).

Accessibility: the only accessibility-specific evidence found is Be My Eyes (service for blind and low-vision users); no platform's own WCAG conformance statement was retrieved - [Be My Eyes](https://www.bemyeyes.com/news/be-my-eyes-reaches-1-million-blind-and-low-vision-users-and-10-million-volunteers/).

Hebrew, Arabic, Russian, Spanish coverage (app listings or site statements): Be My Eyes app lists all four; Zhiyuanhui lists Arabic; Meetup lists Russian and Spanish; JustServe app lists Spanish; Idealist offers Spanish; Hacesfalta is Spanish only; Dobro.rf is Russian only; the Golden, POINT and Engage listings are English only - [iTunes API](https://itunes.apple.com/search?term=be%20my%20eyes&entity=software&country=us&limit=3); [iTunes API](https://itunes.apple.com/search?term=justserve&entity=software&country=us&limit=5); [iTunes API](https://itunes.apple.com/search?term=volunteermatch&entity=software&country=us&limit=5); [Idealist FAQ](https://www.idealist.org/en/about/merger-faq)

### Inferences
- Better Volunteer's distinctive combination (verified hours by geofence, QR or organiser; levels; business-funded rewards; passport profile; Verifiable Credentials; registry-verified nonprofits) does not appear in any of the sources reviewed; the nearest precedents are GivePulse (verifier sign-off), Zooniverse (effort certificate) and Golden (credentials, screening).
- Multilingual breadth (10 languages including Hebrew, Arabic, Russian) exceeds every volunteer marketplace reviewed except possibly the EU Youth Portal (29 site languages, which exclude Hebrew and Arabic on the evidence seen).

### Gaps
- HQ and launch year are not stated for several platforms (Idealist HQ, GivePulse, Engage operator post-transition, Dobro.rf operator, Atados app).
- Hour verification, certificate and gamification features for most platforms were "not stated" on retrieved pages; a hands-on product audit would be needed to confirm absence.
- Pricing for Catchafire, Idealist membership, GivePulse and Reach "When and what we charge" was not retrieved.

---

## 4. What do users and nonprofits complain about or praise, and what gaps could Better Volunteer exploit?

### Takeaway
Across Golden, JustServe, GivePulse, POINT, Idealist and Zhiyuanhui reviews, the dominant complaints are irrelevant or distant search results, stale or filled listings, sign-in and registration failures, crashes, and in the Chinese case advertising and compulsory use for school credit with hour discrepancies. Praise centres on simplicity, free access and local discovery. Each complaint maps onto a Better Volunteer design choice (browse without an account, map and list, verified hours, calendar export).

### Cited Findings

#### App Store review themes (first feed page of most recent reviews; US storefront unless stated)
- Golden: Volunteer Portal (50 reviews, October 2018 to December 2025, sample mean 3.24): praise for easy sign-up, modern design, abundant opportunities in Los Angeles; complaints about results hundreds or thousands of miles away despite filters, few listings outside California, virtual listings shown when disabled, crashes during sign-up, Sign in with Apple problems, outdated listings, and a reviewer objecting to being required to register before viewing opportunities - [Apple review feed](https://itunes.apple.com/us/rss/customerreviews/id=1059267723/sortby=mostrecent/json)
- JustServe (50 reviews, November 2015 to December 2025, sample mean 4.08): praise for simplicity, local discovery by ZIP, free access, community impact; complaints about registration and authentication failures across 2016 to 2025, nearby projects not prioritised, filled or stale listings with external redirects, broken sharing links, incomplete state list, concern about device permissions; feature requests for saved or favourite opportunities, filters separating volunteering from donation requests, push notifications, a map view, and a same-day option - [Apple review feed](https://itunes.apple.com/us/rss/customerreviews/id=1006664302/sortby=mostrecent/json)
- GivePulse (19 reviews, July 2015 to September 2026, sample mean about 3.2): praise for simple hour logging and coordinator messaging; complaints about crashes, login failures, inability to edit logged hours (2024), unintuitive interface, duplicate accounts, slow support, and a 2026 report that an analytics component blocked use on an ad-blocking network - [Apple review feed](https://itunes.apple.com/us/rss/customerreviews/id=633874815/sortby=mostrecent/json)
- POINT (38 reviews, April 2018 to June 2026, sample mean about 4.1): praise for easy local discovery, cause filters, meeting people, tracking service hours for school clubs, reusing an approved background check; complaints about navigation resetting search results, sign-in failures, missing calendar view and device-calendar export, administrators unable to manage volunteers on mobile, privacy of mandatory profile photo and address, unsaved search radius, and no opportunities in Oahu, Reno and Denver - [Apple review feed](https://itunes.apple.com/us/rss/customerreviews/id=1173737657/sortby=mostrecent/json)
- Idealist Job Search app (29 reviews, November 2017 to June 2026, sample mean 2.10): complaints about missing back button, search resetting, login loops, no location filter (one 2026 reviewer sought local volunteering and could not filter by location), crashes; praise for the quality of social-impact listings; reviewers prefer the website; none mention VolunteerMatch - [Apple review feed](https://itunes.apple.com/us/rss/customerreviews/id=1272846567/sortby=mostrecent/json)
- Zhiyuanhui, China (50 reviews dated 19 to 23 October 2026, all 1 star; overall store rating 1.33 from 4,468 ratings): complaints about pop-up advertising, forced redirects to other apps, mandatory third-party installs, repeated logouts, use compelled by schools for volunteer hours, hours or records not credited, slow support, and unverified privacy allegations; no recurring praise. The all-1-star sample may reflect a concentrated burst of reviews and should not be generalised - [Apple review feed China](https://itunes.apple.com/cn/rss/customerreviews/id=959468399/sortby=mostrecent/json); [Apple iTunes Search API China](https://itunes.apple.com/search?term=%E5%BF%97%E6%84%BF%E6%B1%87&entity=software&country=cn&limit=5)

#### Nonprofit and organisation-side signals
- Reach: needed about £200,000 a year; found that charging small charities would deter them and not raise enough income, which signals low willingness to pay among small organisations - [Reach FAQs](https://reachvolunteering.org.uk/closurefaqs)
- Idealist and VolunteerMatch: a single 2024 Trustpilot review criticised advertising fees and a "labour exchange" feel (sample of one) - [Trustpilot](https://www.trustpilot.com/review/volunteermatch.org); Capterra reportedly shows 4.6 from 7 reviews with a reviewer noting it is free for small nonprofits (search-snippet-derived) - [Capterra](https://www.capterra.com/p/168325/YourMatch/reviews/)
- Vendor-claimed outcomes (not independently verified): Golden claims a 22.5 percent increase in sign-ups and 31 percent better retention after a year - search-snippet-derived from a Golden marketing page, [Golden recruitment page](https://goldenvolunteer.com/?p=23) (the specific page carrying the claim was not confirmed)
- Volunteer participation context: 28% of the US population donated time in 2023, below pre-pandemic levels - [WTOP/AP](https://wtop.com/national/2026/06/points-of-light-to-unveil-new-strategy-that-it-hopes-will-ignite-a-volunteerism-boom/)

#### Reddit, G2 and Google Play
- Not collected (search budget exhausted; G2 and Reddit pages are generally blocked to fetch). Galaxy Digital shows G2 4.5 (146 reviews) versus 4.2 elsewhere on its own page - [Galaxy Digital](https://www.galaxydigital.com/)

### Inferences
- Gap 1, relevance: distance-ignoring search and stale listings are the most repeated complaints (Golden, JustServe, Idealist); a proximity-first map and list with freshness controls addresses this.
- Gap 2, friction: forced registration before browsing (Golden) and login failures (JustServe, GivePulse, POINT, Idealist) are common; Better Volunteer's account-free browsing and passkey or social sign-in would differentiate.
- Gap 3, hours trust: GivePulse users cannot edit hours, Zhiyuanhui users report hours not credited, and school-mandated use drives volunteers to platforms they dislike; geofenced or QR-verified hours with portable records address a documented pain point.
- Gap 4, calendar and mobile: requests for calendar export (POINT), map view and favourites (JustServe) match Better Volunteer's ICS export and map; Golden's iOS app has not been updated since July 2025 and Idealist has no volunteer app.
- Gap 5, language: Hebrew, Arabic and Russian are largely unserved by US volunteer marketplaces; this is a differentiator for Israel plus US diaspora, Russian-speaking and Arabic-speaking users.
- Gap 6, no rewards or business-funded incentives were found at any marketplace reviewed, and volunteer-side credentials are limited to certificates (Zooniverse) and unexplained "Credentials" (Golden); the combination of rewards plus verifiable records appears unoccupied, subject to the research limits above.
- Risk: Better Volunteer's reliance on business sponsorship should be tested against Reach's experience (funders retrenching) and Idealist's modest finances.

### Gaps
- No Reddit, G2, Google Play or Trustpilot depth: review evidence is limited to first-page Apple feeds and tiny samples.
- No data on how nonprofits experience Idealist after the 2025 migration (account migration complaints, listing quality).
- No evidence collected on rewards, endorsements or credential competitors beyond the platforms listed; a dedicated search for rewards-based volunteering apps and Open Badges or Verifiable Credential volunteering projects was not completed because the search budget was exhausted.

---

## Follow-up round, 25 October 2026 (consumer marketplaces)

Method note: labels are [fetched] (page or store listing read directly), [fetched, Apple API] (Apple search API), [snippet-only] (search summary, page not read) and [vendor claim]. Google Play figures are the rating and rating count displayed on the store page on 25 October 2026.

### Gap status summary for this file
| Gap | Status | One-line result |
|---|---|---|
| Reach Volunteering closure reversal | Resolved except the date | The board reversed the closure after nine funders and donors pledged support to the end of 2028; the page states no date |
| Points of Light Engage transfer to Galaxy Digital | Partly resolved | The June 2025 release provides for a white-label Engage site at engage.pointsoflight.org, which explains the unchanged site; completion is unconfirmed |
| Google Play ratings for POINT, Golden, JustServe | Resolved | POINT 3.3, Golden 3.9, JustServe 4.4 |

### Reach Volunteering
- The page titled "Reach will remain open" says that funders united to secure the immediate future, that "enough funding has now been pledged to secure Reach's future for the next two years", that the board "has taken the decision to reverse the planned closure with immediate effect", and that a collaboration of nine funders and donors enables it to continue "up to the end of 2028". Named funders: The William Grant Foundation, City Bridge Foundation, The Clothworkers Company, The Henry Smith Foundation, The Lloyds Bank Foundation, The Greater London Authority, This Day, People's Postcode Lottery and a private donor. The page says staff had started notice periods on 1 September and that "we are therefore quite far down the closure path"; the closure process is halted, contracts are being renewed and technical changes undone, and Reach plans to improve efficiency, strengthen earned income and use digital and AI-enabled tools - [fetched: Reach closure page](https://reachvolunteering.org.uk/closure). The homepage carries the same message and states that 5,996 people were placed in 2025 - [fetched: Reach](https://reachvolunteering.org.uk/).
- **Date.** No date appears on either page. Search summaries of trade coverage and a commentary dated 8 September 2026 describe the closure as proceeding and set 10 September 2026 as the deadline for a rescue package; none mentions a reversal - [snippet-only: Civil Society](https://www.civilsociety.co.uk/voices/andrew-purkis-reach-s-closure-presents-a-challenge-to-our-charitable-funders.html); [snippet-only: Reach FAQs](https://reachvolunteering.org.uk/closurefaqs). The reversal therefore falls between the announcement of 1 September 2026 and 25 October 2026, and the FAQ page and the search index still show the closure wording (stale).
- Status: the conflict between the closure wording and the reversal is settled in favour of the reversal; the exact date remains open.

### Points of Light Engage and Galaxy Digital
- A search surfaced the release at pointsoflight.org with the title "Points of Light and Galaxy Digital Announce Strategic Partnership to Advance Volunteer Technology and Data Insights". Per the summary, Galaxy Digital would acquire Engage and take full responsibility for its operations and clients, the agreement was expected to be finalised that summer, and Points of Light would keep a white-label version of Engage hosted at engage.pointsoflight.org and on its main site, plus access to volunteer data for research - [snippet-only: Points of Light](https://www.pointsoflight.org/?p=69630). The page itself still returns HTTP 404, and the Wayback Machine holds no snapshot of that URL - [fetched: Points of Light, HTTP 404].
- On 25 October 2026 engage.pointsoflight.org still presents as "Points of Light Engage" with search, registration and sign-in, and the Internet Archive holds a snapshot dated 11 October 2026; Galaxy Digital's engage URL returns HTTP 404 and its site does not mention Engage - [fetched: Engage](https://engage.pointsoflight.org); [fetched: Galaxy Digital](https://www.galaxydigital.com/engage). Better Impact's March 2026 announcements do not mention Engage in the search summary - [snippet-only: Better Impact](https://support.betterimpact.com/en/articles/13971959-better-together-strengthening-our-partnership-with-you).
- Conclusion: an unchanged Points of Light front end is consistent with the white-label clause, so it no longer indicates a stalled deal. Completion of the transfer is still unconfirmed by any fetched source.

### Google Play ratings (25 October 2026)
| App | Google Play rating | Ratings counted | Downloads | App Store comparison |
|---|---|---|---|---|
| POINT | 3.3 | 92 | 10,000+ | 4.02 from 88 (iOS, updated 22 October 2026) |
| Golden Volunteer Opportunities | 3.9 | 448 | not captured | 4.55 from 1,144 (iOS, last updated 9 July 2025) |
| JustServe | 4.4 | 641 | not captured | 4.57 from 237 (earlier note) |

Sources: [fetched, store page: POINT](https://play.google.com/store/apps/details?id=org.pointapp.point&hl=en&gl=us); [fetched, store page: Golden](https://play.google.com/store/apps/details?id=com.goldenvolunteer.golden&hl=en&gl=us); [fetched, store page: JustServe](https://play.google.com/store/apps/details?id=org.lds.justserve&hl=en&gl=us); [fetched, Apple API](https://itunes.apple.com/lookup?id=1173737657&country=us). POINT's Play listing carries the label "Shares Location", which does not show geofencing. Android ratings are lower than iOS ratings for POINT and Golden, and the counts are small, so the gap may reflect different review populations. Tribu and Ruach Tova are covered in the Israel note.

### Other App Store observations (not requested; for scale context)
- Helper Helper (iOS) holds 4.77 from 2,464 ratings, updated 7 July 2026 - [fetched, Apple API](https://itunes.apple.com/search?term=Rewarding%20Volunteers&entity=software&country=us&limit=4). Volunteer Connection (Digital Cheetah Solutions) holds 4.66 from 3,274, OurVolts "Volunteer Time Tracking" 4.56 from 1,078, and Volunteero (United Kingdom) 4.45 from 53 - [fetched, Apple API](https://itunes.apple.com/search?term=Kindly%20volunteer%20app&entity=software&country=us&limit=4). These products were not audited.

### Gaps (remaining)
- Exact date of the Reach reversal; whether Galaxy Digital completed the Engage transfer; Idealist Carnegie-funded release date; Google Play review text for any product.
