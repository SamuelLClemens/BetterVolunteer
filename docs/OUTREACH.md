# Outreach and marketing plan: Israel and the United States

Written 2026-11-13 from the owner's request (below). Status: DRAFT; every number marked DRAFT is the owner's to change.
It sits beside `docs/MASTER-PLAN.md`: slice SU1 there picks one launch metro per country from data and sends the claim invitations to the 200 nonprofits per metro most likely to use volunteers. This plan covers the people the owner reaches in person: organizers of open volunteer days, city volunteer units and councils, communities, universities and companies. The legal and tax set-up is `docs/ENTITY.md`. Legal questions go to Omer Hanegbi or Omri Siri.

## The owner's words (verbatim, 2026-11-13)
> We also need a full marketing plan with a spreadsheet of contacts I will need to make to get this off the ground. I will need to contact companies to get them on board and I will need to connect with volunteer orgs and also places where volunteers already congragate, in israel I know of oneday social volunteer that runs weekly volunteer days, but things like that in the usa need to be reached out to and I have a relationship with OneDay in israel, but more like that in israel to get volunteer on board

## Decided (owner, 2026-11-13)
- Outreach starts in five cities: Jerusalem and Tel Aviv-Yafo in Israel; New York City, Philadelphia and Boston in the United States; then the rest.
- Invitations to volunteers still open in one metro per country first (`docs/MASTER-PLAN.md` decision 4). The partners won in these five cities are the data SU1 uses to propose that metro.

## The contact sheet
- File: `../BV-outreach/BetterVolunteer-outreach.xlsx`, beside this repository and outside it on purpose: `scripts/check.py` refuses office files, and the sheet will hold people's names once the owner adds them. Never commit it, and never paste its private columns into a prompt or an outside service.
- 175 organizations: Israel 66, United States 109. Each website was loaded on 2026-11-13; 27 rows (Israel 5, United States 22) say "no" with the reason, usually a site that refuses automated reading. A random sample of 16 contact pages reloaded at the end: 14 answered 200 and 2 answered 403 (bot protection).
- No person's name, email or phone was collected: each row names a role to approach and a public contact page.
- Tabs: Read me, Israel, United States, Pipeline (counts by status, city and wave, all formulas), Fiscal sponsors (from `docs/ENTITY.md`).
- Waves: 1 = the five cities and national partners marked A (36 rows, OneDay first); 2 = the other rows for those cities and national partners marked B (80 rows); 3 = other cities, national rows marked C and programmes for people under 18 (59 rows).
- Status values: Not contacted, Contacted, Replied, Meeting held, Pilot agreed, Live, Paused, Declined. Only the yellow columns are for typing.

## The idea in one line
Organizations that already run open volunteer days, as OneDay does, bring both sides at once: their days fill the calendar and their regulars fill the days. Start with them; companies follow verified hours, and city units, councils and federations add trust.

## Audiences
| Audience | What they get | First ask | On the sheet (examples) |
|---|---|---|---|
| Organizers of open volunteer days | sign-ups, reminders, verified hours by QR code or location, levels that bring regulars back | put the weekly days on the site; co-host one launch day | OneDay, Leket Israel, Latet, HaShomer HaChadash; New York Cares, Boston Cares, Philabundance, MANNA, Repair the World |
| City units, councils, federations | one public picture of volunteering in their city | advice, an endorsement and a shared launch day | Tel Aviv-Yafo Volunteer Unit, Israeli Volunteering Council; NYC Service, UJA-Federation of New York, Jewish Federation of Greater Philadelphia, Combined Jewish Philanthropies |
| Communities where volunteers gather | volunteering with people like them | share the launch day with members | Nefesh B'Nefesh, ESRA, AACI, Janglo; Mem Global, JCC Association of North America |
| Universities (members 18 and over) | verified hours for scholarships and CVs | a student-union day each semester | Tel Aviv University, Hebrew University; Phillips Brooks House at Harvard |
| Nonprofits with volunteer programmes | a free page, recurring days, an hours report | claim the page and post the next day | Yad Sarah, ELEM; Food Bank For New York City, Habitat for Humanity Philadelphia |
| Companies | employee volunteering with verified hours; thanking volunteers through the 5 percent pledge | a team at a launch day, then the pledge | Bank Hapoalim, Mobileye, NiCE; Payoneer, Comcast (Comcast Cares Day) |
| CSR networks | introductions to many companies | a talk or a newsletter item | Maala, Matan; Pledge 1%, CECP |
| Platforms | a mutual listing (R1a link-out) | link to each other | Ruach Tova, Good Deeds Day; Idealist, Points of Light |

## What we say
- Tagline: "Amplify Your Altruism".
- To an organizer: more people at your weekly days, every hour verified, at no cost.
- To a company: your team volunteers together, the hours are verified, and active volunteers in your city are thanked in your name.
- To a city unit or council: one place to see and join volunteering in your city, in Hebrew and English.
- Facts we may use today: every registered nonprofit in both countries already has a page waiting to be claimed; hours are verified by location, a QR code or the organizer.
- Never say before counsel approves the wording (ENT-8, items 69 and 73): "tax-deductible", "501(c)(3)", "registered nonprofit" or "ע"ר" before the certificate exists; "a fiscally sponsored project of ..." only once the agreement is signed. Sponsored-day wording goes to review first (`docs/VISION.md` section 11, item 9).

## Phases (week 1 is the week of 16 November 2026)
### Phase 0, weeks 1 and 2: the kit, before the first message
1. A mailbox on bettervolunteer.org that someone reads (`docs/LAUNCH.md` owner action 2; the repository records none yet).
2. Claude drafts: a one-page sheet per audience in English and Hebrew, a ten-slide deck built on the sample screens (`scripts/sample_shots.py`, made-up data), the first messages below, and a two-minute demo script for the owner to record. Built on 2026-11-13 in `../BV-outreach/kit/`, outside the repository; its README lists each item, its status and the owner's open decisions. The Hebrew is a machine draft until a native speaker reads it.
3. The owner fixes the partner offer for organizers (free, listed first in their city, a co-branded launch day) and checks the company offer (the 5 percent pledge on `/businesses/`).
4. Pilot partners join by staff invitation, because invitation-only stays on until legal item 55 opens the nonprofit door.

### Phase 1, days 1 to 30: anchor partners (Wave 1)
- Israel: OneDay first, as a pilot in Jerusalem and Tel Aviv-Yafo: their weekly days on the site with QR check-in, and one joint launch day. Then the Tel Aviv-Yafo Volunteer Unit, the Israeli Volunteering Council, Leket Israel, Latet, HaShomer HaChadash, Nefesh B'Nefesh and ESRA, the Tel Aviv University unit, Maala and Matan for companies, and Ruach Tova for Good Deeds Day.
- United States: New York Cares, Boston Cares, Philabundance and MANNA; Repair the World (the closest match to OneDay); the Jewish Federation of Greater Philadelphia, JCC Association and Mem Global; Points of Light and Pledge 1%; and the Israeli-founded companies with New York offices (Payoneer, NiCE), which bridge both markets.
- Targets by day 30 (DRAFT): 3 organizers agreed per city; 1 launch day booked in each country; 10 companies in conversation per country.

### Phase 2, days 31 to 90: launch days and the first metro
- One launch day per city, co-hosted by its anchor organizer.
- SU1 proposes one metro per country from the counts these partners create; the owner confirms. Invitations open there once it has 30 upcoming opportunities in the next 30 days from 10 nonprofits (`docs/MASTER-PLAN.md` section 12, DRAFT).
- Companies bring a team to a launch day, then take the pledge; Maala, CECP and Pledge 1% make introductions.
- Martin Luther King Jr. Day of Service (Monday 18 January 2027) is the first US moment for a joint day.
- Targets by day 90 (DRAFT): the first metro of each country passes the invitation gate; every other launch city has 3 organizers live; 5 pledged companies per country.

### Phase 3, days 91 to 180: national days and the next cities
- Dates in `data/national-days.json`: Global Volunteer Month from 1 April 2027 and Good Deeds Day on 11 April 2027 in both countries (the main joint moment; ask Ruach Tova in Phase 1), National Public Lands Day on 25 September 2027. International Volunteer Day (5 December 2026) and GivingTuesday (1 December 2026) come too early for launch days: use them only to name the founding partners, and ask for no money before the sponsor agreement.
- The second metro in each country opens when the first one holds its numbers (`docs/MASTER-PLAN.md` section 13).
- Then the rest: Haifa and Be'er Sheva; Chicago, Los Angeles, Washington DC, Atlanta, the San Francisco Bay Area and South Florida (Wave 3 rows are already on the sheet).

## Weekly rhythm
1. Monday: Claude drafts the week's messages from the sheet (20 new contacts, Wave 1 first), each one built from the organization's public page.
2. During the week: the owner sends, calls and meets; at most two follow-ups, a week apart.
3. Friday: the owner updates Status, Last contact and Next step; Claude reads the Pipeline tab and proposes the next week.
4. Monthly: the measures below, and the next list (another city or audience).

## Measures (weekly)
- Pipeline (sheet): contacts made, replies, meetings, pilots agreed, partners live, per city.
- Supply and demand per metro: `docs/MASTER-PLAN.md` section 13 (verified hours per month, upcoming opportunities, show-up rate).
- Companies: pledges and team days per city.

## First messages (English; Claude writes the Hebrew and builds each one from the sheet)
Send each one person to person from the domain mailbox, never to a bought or scraped list. Israel's anti-spam rule (Communications Law, section 30A) is stricter than the US CAN-SPAM Act; legal item 87 covers bulk invitations, and counsel should also confirm these one-to-one messages.

Message 2 does not say that a company can see its own team's hours. On 2026-11-13 no company view of a team existed in the code (every use of "team" there meant a nonprofit's own staff). Slice BZ2 (company volunteering) merged on 2026-11-25 (pull request 191), but its five switches in `data/company.json` are all OFF, so the clause stays out. Add it only once company team numbers (`team_enabled`) and joining by work email (`join_enabled`) are both ON and the items their rows name in `docs/SWITCHES.md` are settled; word it to match what that view shows: counts only, never a name, and "Fewer than 10" for any figure under 10 people.

1. Organizer of open volunteer days
   > Subject: More people at your volunteer days, every hour verified
   > Hello [name], I run Better Volunteer (עדיף להתנדב), a free site where people find volunteer days near them, check in with a QR code and keep a verified record of their hours. We are starting in [city] and would like your [weekly days] to be among the first on it, at no cost to you. Could we have twenty minutes next week to show you, and to plan one launch day together?
2. Company
   > Subject: Your team's volunteering, verified, in [city]
   > Hello [name], Better Volunteer lets employees join local volunteer days and keeps a verified record of the hours they give. Companies that join early thank active volunteers in [city] with a member benefit. May I show you how it works, and invite your team to our [city] launch day on [date]?
3. City unit, council or federation
   > Subject: One place to join volunteering in [city]
   > Hello [name], Better Volunteer brings the volunteer days of [city]'s nonprofits into one calendar, in Hebrew and English, with hours verified on the spot. Before we open to the public we would value your advice and, if it fits, your support for a launch day. Would a short meeting suit you?
4. Community group or university
   > Subject: A volunteer day for your members in [city]
   > Hello [name], we are opening Better Volunteer in [city] with a launch day on [date]. Members sign up in a minute, volunteer together and keep a verified record of their hours. May we share the day with your community, or plan one just for your members?

## Who does what
- The owner: relationships, calls, meetings and demos; signs pilot agreements; records the demo; posts on LinkedIn in their own name.
- Claude: the kit (one-pagers, deck, Hebrew versions), the weekly drafts, the Friday pipeline review, research for the next cities and audiences, and any site change a partner needs (built OFF behind a switch).
- Omer Hanegbi or Omri Siri: a pilot partner agreement (what data each side keeps), the sponsor and launch-day wording, the email rule above, and the rule for people under 18 (items 1 and 71).

## Risks and rules
- An empty city loses volunteers: invitations open only behind the gate in `docs/MASTER-PLAN.md` section 12.
- Rewards before businesses: Perks keeps saying that no business has listed a benefit until one has.
- Members are 18 or over for now: programmes for people under 18 (National Honor Society, Key Club, youth movements) stay in Wave 3 until counsel answers. The Presidential Volunteer Service Award has been paused since 27 May 2025 (sheet row and source), so a verified-hours record may matter to adults and schools later.
- OneDay is a relationship to protect: offer value first, ask for no exclusivity, and share every number with them.
- The Israeli site at il.bettervolunteer.org is not live: slice CS2 lists two owner steps (a Neon project and the `il` DNS record, `docs/SPRINT.md`), and the address did not resolve on 2026-11-13. Confirm its date before promising OneDay or any Israeli partner a launch day on it.
- Privacy: contacts' names and emails live only in the sheet, never in this repository.
