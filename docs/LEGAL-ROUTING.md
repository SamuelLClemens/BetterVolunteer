# Legal routing table (questions only)

Purpose: one place that lists every switch and feature that touches a legal, contract, privacy, tax or compliance question, with its current state, the question to ask and the contact.

## Rules for this file

- It states questions only. It gives no legal advice and records no answer.
- Nothing in it switches anything ON. The owner decides every switch (`docs/SWITCHES.md`), and a build session changes a switch only on the owner's instruction.
- The owner decides which questions are sent and when. No build session sends any of them.
- Every row routes to **Omer Hanegbi or Omri Siri**. Neither the table nor a build session answers a legal, contract or tax question.
- When a contact answers, the answer is recorded in the Decisions table of `docs/LEGAL-DECISIONS.md` and in `docs/PLAN.md`, not here.

## Where each source lives

- States: `docs/SWITCHES.md` (refreshed 2026-12-01 against `data/*.json`). A state in this file is the state shown there. Where the two disagree, `data/*.json` on `main` is the authority.
- Item numbers: the legal items of `docs/PLAN.md`. The sheet with the full wording, what each item gates and what is live is `docs/LEGAL-DECISIONS.md`. Items for counsel on contracts, entities, employment and tax are also in `docs/COUNSEL-LIST.md`.
- Wording of the questions below is a short form. Send the full text from `docs/LEGAL-DECISIONS.md` or `docs/PLAN.md`.
- "ON ahead of counsel" means `docs/SWITCHES.md` records that the owner switched it ON before an answer arrived. It is a statement of state, not of legality.
- The sandbox forces every held switch ON. That never changes the state on the real site.

## 1. Minors and age

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 86 (a), 145 | Quests for members under 18 (`data/quests.json` `minors_enabled`) | OFF | May a member under 18 take part in quests, and under what age band and consent rules? | Omer Hanegbi or Omri Siri |
| 86 (a), 208 | Minors in recaps, kudos, chat, follows and the calm list (`data/belonging.json` `minors_enabled`) | OFF | May a member under 18 use these social parts, and if so, how must contact with adults be separated? | Omer Hanegbi or Omri Siri |
| 86, 192, 197, 362 | Minors in socials (`data/socials.json` `minors_enabled`) | OFF | Same question for after-good socials; also the rule for any event where alcohol could be present. | Omer Hanegbi or Omri Siri |
| 150 (b), 86 | Minors in the journal (`data/memories.json` `minors_enabled`) | OFF | May a member under 18 keep a journal, and with photos? | Omer Hanegbi or Omri Siri |
| 373, 86 | Minors and credentials (`data/credentials.json` `minors_enabled`) | OFF | May a member under 18 hold a signed credential? | Omer Hanegbi or Omri Siri |
| 86 (a), 192, 197 to 207 | Crews and bring a buddy (`data/crews.json` `crews_enabled`, `buddy_enabled`) | OFF | Which age rules apply to crews and to a place held for a friend? | Omer Hanegbi or Omri Siri |
| 107 | Minimum age and minors in OP1 roles | Built; no age is stored, so nobody counts as a minor | What minimum age and what parental consent apply to a volunteer day or role? | Omer Hanegbi or Omri Siri |
| 115 | Family filter (`data/find.json` `good_for.families`) | ON ahead of counsel | Does tagging a day "good for families with children" create any duty for the nonprofit or the site? | Omer Hanegbi or Omri Siri |
| 115 | Teen filter (`data/find.json` `good_for.teens`) | OFF (owner's decision of 2026-11-19) | Same question for teens, and what must be shown beside the tag? | Omer Hanegbi or Omri Siri |
| 71 | Sponsors and children under 18 (`data/revenue.json` `ads_enabled`) | OFF | May a sponsor line be shown near a member under 18? | Omer Hanegbi or Omri Siri |
| 94 | Recap photos (SO2) | See `docs/LEGAL-DECISIONS.md`, item 94 | May a recap hold a photo of a child? | Omer Hanegbi or Omri Siri |
| 24, 37, 38 | Photo rules (see section 3) | See section 3 | Which rules apply to a photo of a person under 18? | Omer Hanegbi or Omri Siri |
| RT1 | Ratings and red flags | OFF | The build records nothing about a minor. Confirm that rule is sufficient. | Omer Hanegbi or Omri Siri |

## 2. Data collection, location and privacy

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 5 (C5) | Map tiles on pages with a map | Live | Is the privacy notice wording for the map sufficient, or must tiles be proxied or self-hosted? | Omer Hanegbi or Omri Siri |
| 5 (C7), 33 | Check-in position (derived data: inside or outside, distance, phone accuracy) | Live | Is derived data acceptable, how long may it be kept, is one tap on "Allow location and check in" valid consent, and is an automatic geofence verification a record the site may hold? | Omer Hanegbi or Omri Siri |
| 21 | Location withdrawal and reading counts (H4) | Live | Must withdrawal of agreement be possible in the app, and how must it be recorded? | Omer Hanegbi or Omri Siri |
| 5 (privacy) | Retention and sharing of stored data | Live | What retention periods and sharing terms must the privacy notice state? | Omer Hanegbi or Omri Siri |
| 43, 97 | Visit counter (`data/analytics.json` `enabled`; Israeli host included) | ON | Is the counter provider a processor, and what must the notice state, in each country? | Omer Hanegbi or Omri Siri |
| 13 | Hours report with members' display names (`BV_HOURS_REPORT`) | ON ahead of counsel | What notice and basis apply to a nonprofit downloading volunteers' display names with their hours? | Omer Hanegbi or Omri Siri |
| 129 | Private volunteer notes (`data/volunteers.json` `notes_enabled`) | ON | What may a nonprofit store in a private note, for how long, and must the volunteer be able to see it? | Omer Hanegbi or Omri Siri |
| 116 | Saved searches and their digest (`data/find.json` `saved.enabled`) | ON | What consent and retention apply to a stored search and its emailed digest? | Omer Hanegbi or Omri Siri |
| 45 to 50 | Calendar feeds (`data/external_feeds.json` `enabled`) | ON | What terms apply to reading and showing a nonprofit's calendar feed? | Omer Hanegbi or Omri Siri |
| 109 | Declared skills and skill alerts (member opt-in) | Live | What basis and retention apply to skills a member declares? | Omer Hanegbi or Omri Siri |
| 108 | Private site address (`Event.private_site`) | Live | When may a day's address be withheld and then shown, and to whom? | Omer Hanegbi or Omri Siri |
| 19, 510 to 518 | Identity check (ID1; `BV_IDENTITY_PROVIDER`, `data/identity.json`) | OFF (unset) | What may be sent to and kept by the verification provider, in each country? | Omer Hanegbi or Omri Siri |
| 514 | In-person identity check by a team member (`in_person_enabled`) | OFF | May a nonprofit record that it checked a volunteer in person, and what may it keep? | Omer Hanegbi or Omri Siri |
| 147, 148, 430 to 438 | Employer search and nonprofit search (`data/talent.json`) | OFF | What consent, notice and retention apply when members are searchable by skill by employers or nonprofits? | Omer Hanegbi or Omri Siri |
| 136 | Demand insight (`data/volunteers.json` `demand_enabled`) | OFF | Is a count of members near a nonprofit, with a floor of 10, acceptable? | Omer Hanegbi or Omri Siri |
| 127 | Counts of members near a nonprofit in outreach (`data/supply.json`) | OFF | Same question for outreach emails. | Omer Hanegbi or Omri Siri |
| 151 (a), 251 to 253 | Profile view totals (`views_enabled`) | OFF | Is a daily total with no viewer stored acceptable, and what must the notice state? | Omer Hanegbi or Omri Siri |
| 254 | Members reached by benefits a donor gave (`reach_enabled`) | OFF | Is a count of members who held or used a unit acceptable to show a donor? | Omer Hanegbi or Omri Siri |
| 151 (b), 250, 255 to 258 | Monthly impact email (`digest_enabled`) | OFF | What consent and unsubscribe rules apply to the monthly impact email? | Omer Hanegbi or Omri Siri |
| 168, 173 | Growth numbers for a business's team (`data/business_page.json` `growth_enabled`) | OFF | Is a count of volunteer-customers, with a floor of 10, acceptable to show a business? | Omer Hanegbi or Omri Siri |
| 175 | Company team numbers (`data/company.json` `team_enabled`) | OFF | What consent applies when colleagues tick "Count my verified hours" for an employer? | Omer Hanegbi or Omri Siri |
| 91, 182 to 188 | Get help services and search (`data/gethelp.json`) | OFF | What rules apply to listing services for people in need, to the crisis lines shown, and to a search that stores nothing? | Omer Hanegbi or Omri Siri |
| 213, 214 | Day chat (`data/belonging.json` `chat_enabled`) | OFF | What rules apply to a chat between attendees, including keeping messages for 30 days and reporting? | Omer Hanegbi or Omri Siri |
| 150 (c), 334 | The journal (`data/memories.json` `journal_enabled`) | OFF | What notice and deletion rules apply to private journal entries? | Omer Hanegbi or Omri Siri |
| 331, 332, 335, 336 | Sharing a memory (`sharing_enabled`) | OFF | What rules apply when a member shares an entry with connections? | Omer Hanegbi or Omri Siri |
| 372 | Credential addresses open to people who are not members (`data/credentials.json` `verify_enabled`) | OFF | May a person who is not a member open a public credential address? | Omer Hanegbi or Omri Siri |
| 370, 374 to 376 | Signed credentials (`issue_enabled`) and recognising the other country's credential (371, `recognition_enabled`) | OFF | What rules apply to issuing and verifying a signed credential, and to checking another country's key? | Omer Hanegbi or Omri Siri |
| 600 | Free WhatsApp invitations (`data/whatsapp_invites.json`) | OFF | Does a link that opens the person's own WhatsApp with a prefilled message raise any consent question? | Omer Hanegbi or Omri Siri |
| 390, 391 | Next volunteer day kept on the phone (`data/app.json` `offline_card_enabled`) | OFF | What notice applies to data kept on the device? | Omer Hanegbi or Omri Siri |
| 490 to 493 | Printed card, team scan and assisted members (`data/paper.json`) | OFF | What rules apply to signing up a person with no email at a table screen? | Omer Hanegbi or Omri Siri |

## 3. Photos, images and third-party content

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 24, 36 | Member and organization photos (E1, E1b, AV1; `data/media.json`) | Live | What rights confirmation, takedown route and retention apply to uploaded photos? | Omer Hanegbi or Omri Siri |
| 37, 38 | Photo safety and reports (E3a, E1b; `data/safety.json`) | Live | What must happen when a photo is reported, hidden and appealed? | Omer Hanegbi or Omri Siri |
| 66 | Nonprofit contact and banner (`data/org_profile.json` `enabled`) | ON | May a nonprofit publish its own contact details and images, and what must it confirm? | Omer Hanegbi or Omri Siri |
| 163 | Business logo and banner (`data/business_page.json` `images_enabled`) | OFF | Same question for a business, including a report route. | Omer Hanegbi or Omri Siri |
| 150 (a), 150 (b), 330 | Photos in the journal (`data/memories.json` `photos_enabled`) | OFF | What rules apply to a member's own photos, including location data and photos of other people? | Omer Hanegbi or Omri Siri |
| 9 | Crowd hero image (`apps/pages/static/pages/img/hero-crowd*.jpg`) | Live (shown while the licence is unconfirmed, by the owner's decision of 2026-10-19) | Is the licence to show the archived crowd image confirmed, and what is the claim risk? | Omer Hanegbi or Omri Siri |
| 51 to 54 | Registry lists (`data/registry_lists.json`) | OFF | Which licence and attribution line does each open list need? | Omer Hanegbi or Omri Siri |
| none (NPS feed) | National Park Service events feed (`data/external_feeds.json` `nps_enabled`) | ON | Are its terms and attribution requirements met? (`docs/SWITCHES.md` records them as not yet checked.) | Omer Hanegbi or Omri Siri |
| 59, 60 | National days and platform links (`data/national-days.json`, `data/external-links.json`) | ON | What rules apply to naming and linking to other platforms and to national days? | Omer Hanegbi or Omri Siri |
| 20, 88 | Guide character and logo (`data/mascot.json` `enabled`) | ON ahead of counsel | What trademark and licence position applies to the logo figure and the character? | Omer Hanegbi or Omri Siri |
| 537, 540 | Link-preview card (`data/profile_share.json` `card_enabled`) | OFF | May a generated picture with level and hours represent a public profile in a link preview? | Omer Hanegbi or Omri Siri |
| 539, 541 | LinkedIn "Add to profile" (`linkedin_enabled`) | OFF | May the site send the title, issuer and passport address to LinkedIn's form? | Omer Hanegbi or Omri Siri |

## 4. Terms, entity and contract

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 42 | Privacy notice, terms and accessibility statement (`data/legal.json`) | OFF (the code refuses without counsel's name and date) | What text and approval are needed for each page before it is shown? | Omer Hanegbi or Omri Siri |
| 42 | About and Contact pages (`data/about.json`) | OFF | Which entity name, named person and address must the pages show? | Omer Hanegbi or Omri Siri |
| 39 | Waiting list (`data/waitlist.json`) | See `docs/LEGAL-DECISIONS.md`, item 39 | What consent and retention apply to a waiting-list address? | Omer Hanegbi or Omri Siri |
| 40, 41 | Nonprofit and business page wording (L5a, L7, L6a) | Live | Is the wording of the offer and claims on these pages acceptable? | Omer Hanegbi or Omri Siri |
| 61, 62 | Invitation emails and where a member lives | Live | What rules apply to invitation expiry and to storing where a member lives? | Omer Hanegbi or Omri Siri |
| 55 | Nonprofit sign-up before volunteers (`BV_NONPROFIT_OPEN`) | Closed on the owner's decision of 2026-11-19 (`docs/SWITCHES.md` still describes the earlier plan; verify against `main`) | What consent line and what authority statement must a person give when registering an organization? | Omer Hanegbi or Omri Siri |
| 56 to 58 | Nonprofit door: waiting card, staff review, recurring days | Live behind the closed door | What review and retention rules apply to a registration and to recurring days? | Omer Hanegbi or Omri Siri |
| 125 to 128 | Invitations to nonprofits (`data/supply.json` `enabled`) | OFF | What rules apply to emailing a nonprofit that did not ask, including opt-out and frequency? | Omer Hanegbi or Omri Siri |
| 87 | Invitations to nonprofits (SU1 policy) | See `docs/LEGAL-DECISIONS.md`, item 87 | Same question as the policy behind rows 125 to 128. | Omer Hanegbi or Omri Siri |
| 135 | Widget, badge and share links (`data/volunteers.json` `embed_enabled`) | OFF | What terms apply when other sites frame a nonprofit's card and badge? | Omer Hanegbi or Omri Siri |
| 602 to 608 | Day proposals (`data/proposals.json` `enabled`) | OFF | What host statement and risk statement are needed when a volunteer or business proposes a day? | Omer Hanegbi or Omri Siri |
| 470 to 478 | Waivers (`data/waivers.json` `enabled`) | OFF | May a nonprofit's waiver be collected with a tick box, kept per version and deleted with the account? | Omer Hanegbi or Omri Siri |
| 13 | Waivers and hour downloads (C14, C16) | Waivers OFF; hours report ON | Same as the waiver and hours-report rows. | Omer Hanegbi or Omri Siri |
| 530 to 534 | Posting limit on a member (`data/safety.json` `restrictions_enabled`) | OFF | What process and notice apply when staff restrict a member's posting? | Omer Hanegbi or Omri Siri |

## 5. Money, benefits, vouchers and tax

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 14, 154 to 158 | Benefit engine: offers, allocation and ledger (`data/benefits.json` `enabled`) | OFF | What rules apply to a business offering a benefit to a volunteer in return for verified hours? | Omer Hanegbi or Omri Siri |
| 159 to 162 | Donate and the Community Pool (`pool_enabled`) | OFF | What rules apply to a member donating a benefit to a pool and to a nonprofit nominating members for first access? | Omer Hanegbi or Omri Siri |
| 450 to 454 | Vouchers: show a claimed unit and record it once (`vouchers_enabled`) | OFF | What rules apply to a code shown at a counter and recorded as used? | Omer Hanegbi or Omri Siri |
| 560, 561, 574, 575 | Giving pledges (`data/giving.json` `pledges_enabled`) | OFF | What rules apply to a business pledging an item, service, gift card, discount total or donation? | Omer Hanegbi or Omri Siri |
| 569, 587 to 589 | Donation pay (`data/giving.json` `donation_pay_enabled`) | OFF | What registration, receipt and payment-provider rules apply to taking a gift by card or wallet? | Omer Hanegbi or Omri Siri |
| 153, 554 | Donate button on the Impact page (`data/impact.json` `donate_enabled`) | OFF | What rules apply to a donate link, and to the site giving no hour a money value? | Omer Hanegbi or Omri Siri |
| 67, 71 to 73 | Sponsor slots (`data/revenue.json` `ads_enabled`) | OFF | What disclosure, privacy, creative and terms rules apply to a sponsor slot? | Omer Hanegbi or Omri Siri |
| 68, 70 | Ad-free membership (`adfree_enabled`) | OFF | What VAT, sales tax, refund, cancellation and provider rules apply to the fee? | Omer Hanegbi or Omri Siri |
| 69 | Donations and fundraising (the `Payment` record of kind donation) | Not built (no route exists) | What registration and receipt rules apply to fundraising for a nonprofit? | Omer Hanegbi or Omri Siri |
| 93, 169 to 171 | Sponsored volunteer days and quests (`sponsored_days_enabled`, `sponsored_quests_enabled`) | OFF | What labelling and disclosure rules apply to a business sponsoring a day or quest? | Omer Hanegbi or Omri Siri |
| 231 | Community goals and their sponsors (`data/goals.json`, `sponsored_goals_enabled`) | OFF | Same question for a business named on a community thermometer. | Omer Hanegbi or Omri Siri |
| 230, 232 to 237 | Community goals (`data/goals.json` `enabled`) | OFF | Any rule on showing the month's verified hours per metro? | Omer Hanegbi or Omri Siri |
| 164 to 167 | Business contact, directory, badge tiers and window sticker (`data/business_page.json`) | OFF | What rules apply to a business page that names tiers, a directory and a printed sticker that carries the site's name? | Omer Hanegbi or Omri Siri |
| 152, 178, 180 | Volunteer grants (`data/company.json` `grants_enabled`) | OFF | What tax and contract rules apply to a business pledging an amount per verified hour? | Omer Hanegbi or Omri Siri |
| 90, 174 to 181 | Company volunteering: work-email join, public team numbers and team days | OFF | What employment, consent and data rules apply to colleagues joining by work email and to paid volunteer time? | Omer Hanegbi or Omri Siri |
| 583 to 586 | Google Wallet pass (`data/wallet.json` `google_enabled`) | OFF | What terms apply to issuing a wallet pass? (Apple Wallet is not built.) | Omer Hanegbi or Omri Siri |
| 360, 361, 368 | Alcohol and a sponsored line at a social (`data/socials.json`) | OFF | What rules apply to a venue serving alcohol after a volunteer day and to a sponsored line? | Omer Hanegbi or Omri Siri |
| 358, 359, 363 to 367, 369 | After-good socials (`data/socials.json` `socials_enabled`) | OFF | What rules apply to a partner business hosting a social for volunteers? | Omer Hanegbi or Omri Siri |

## 6. Ratings, flags and safety

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 6, 16, 109, 189 to 193 | Ratings of volunteers and red flags (`data/ratings.json` `volunteer_ratings_enabled`) | OFF | What process, notice, retention (24 months by default) and right of reply apply to a rating or flag on a volunteer? | Omer Hanegbi or Omri Siri |
| 194 to 196 | Volunteer's answer and staff review of a flag | OFF | What review standard applies, and when may a flag be referred to the police? | Omer Hanegbi or Omri Siri |
| 105, 106 | Background-check and police-certificate requirements (`data/skills.json` `checks_enabled`) | ON | What may a nonprofit require from a volunteer, what may the site show, and what may it keep? | Omer Hanegbi or Omri Siri |
| 92 | Role requirements (OP1) | Live | What rules apply to a skill or qualification requirement on a role? | Omer Hanegbi or Omri Siri |
| MS1 | Messaging safety queue (`data/messaging.json` `enabled`) | ON | What reporting, review and retention rules apply to member messages? | Omer Hanegbi or Omri Siri |

## 7. Jobs and employment

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 80 | Job openings (`data/jobs.json` `enabled`) | ON | What liability follows from listing an employment opening? | Omer Hanegbi or Omri Siri |
| 81 | Discrimination wording in a posting | ON | What wording must be screened before an opening appears? | Omer Hanegbi or Omri Siri |
| 82 | Who may post an opening | ON | Who may post, and what must the site check? | Omer Hanegbi or Omri Siri |
| 83 | Pay and information shown | ON | What pay and information must or may a posting show? | Omer Hanegbi or Omri Siri |
| 84 | Reports, hiding and retention of an opening | ON | What notice and reply rights apply when staff hide an opening? | Omer Hanegbi or Omri Siri |
| 137 | Structured data for paid openings (`data/jobs.json` `structured_data`) | OFF | Any rule on publishing an opening as search-engine job data? | Omer Hanegbi or Omri Siri |
| 147, 148 | Employer and nonprofit search (see section 2) | OFF | See section 2. | Omer Hanegbi or Omri Siri |
| 350 to 355 | Professional page, recommendations and record link (`data/professional.json`) | OFF (`page_enabled` always on; others OFF) | What rules apply to a recommendation, and to a record link a member makes with an expiry? | Omer Hanegbi or Omri Siri |

## 8. Per-country rules (United States and Israel)

| Item | Switch or feature | State | Question to ask | Contact |
| --- | --- | --- | --- | --- |
| 85 | Country split (CS3) | Built | What notice and basis apply to moving members between the two country sites? | Omer Hanegbi or Omri Siri |
| 95 | Israeli data location and processors | See `docs/LEGAL-DECISIONS.md`, item 95 | Where may Israeli members' data be stored and which processors may be used? | Omer Hanegbi or Omri Siri |
| 96 | One sending domain with a country in the sender name | See item 96 | Is one sending domain acceptable for both countries? | Omer Hanegbi or Omri Siri |
| 98 | Claim documents in Israel | See item 98 | Where and how long may claim documents be kept? | Omer Hanegbi or Omri Siri |
| 99 | Passkeys across both hosts | See item 99 | Any rule on one passkey working across both hosts? | Omer Hanegbi or Omri Siri |
| 100 | Telling members before the move | See item 100 | What notice must members receive before the move? | Omer Hanegbi or Omri Siri |
| 101 | Old Israeli addresses forward (`data/countrysplit.json` `redirects_enabled`) | OFF | Any rule on redirecting old Israeli addresses? | Omer Hanegbi or Omri Siri |
| 102 | Accounts on both sites | See item 102 | May one person hold an account on both sites? | Omer Hanegbi or Omri Siri |
| 44, 63, 64 | Languages (`data/languages.json`); Hebrew and Arabic reading | Only English is live | What review of machine-translated legal text and which notice is required before a language goes live? | Omer Hanegbi or Omri Siri |
| 440 | Israel-facing globe (`data/mascot.json` `il_globe.enabled`) | OFF | Any rule on a country-specific version of the logo figure? | Omer Hanegbi or Omri Siri |
| 55 | Israeli nonprofit door (`IL_NONPROFIT_OPEN`) | Closed | Same questions as the nonprofit sign-up row, under Israeli rules. | Omer Hanegbi or Omri Siri |

## Summary of what is switched ON today

These are the switches that `docs/SWITCHES.md` lists as ON, each with its open question in the tables above:

- Visit counter (43)
- Saved searches (116)
- Platform links and national days (59, 60)
- Calendar feeds (45 to 50)
- Private volunteer notes (129)
- Background checks and police certificates (105, 106)
- Nonprofit contact and banner (66)
- Job openings (80 to 84)
- Quests (143, 146)
- Family filter (115)
- Hours report (13)
- Guide character (20, 88)
- National Park Service feed (no item number)
- Messages (the safety queue adds no switch)
- Staff measures, response inbox and Impact panel (no legal item)

Everything else in the tables is OFF or held, and the owner decides when each question is sent.

## Gaps to check before sending

- The "See `docs/LEGAL-DECISIONS.md`" rows have no state quoted here because `docs/SWITCHES.md` does not state one. Read the item's "Live today" line.
- Item numbers 74 to 79, 103, 104, 110 to 114 and 117 to 124 are not defined anywhere in the repository (`docs/LEGAL-DECISIONS.md`).
- The written confirmation of Omri Siri's delegation of sign-off authority is not filed (`docs/LEGAL-DECISIONS.md`, "Note on authority").
- The "Live today" lines of the legal sheet date from 2026-11-11 and 2026-11-13. Trust `data/*.json` on `main` over them.
