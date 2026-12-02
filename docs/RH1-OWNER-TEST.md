# RH1 owner test script (volunteer, organization, business, phone)

Purpose: one short pass through the whole site on the sandbox, with a pass or fail box on every line. The full step list with every detail stays in `docs/TESTING.md`; this file is the fast version for the owner's sign-off round (slice RH1, `docs/MASTER-PLAN.md`).

An assistant cannot run this round for you: it needs your eyes and your judgement. Everyone in the sandbox is made up, and no email leaves the Mac.

## How to use this file

1. Work from top to bottom. One row is one small action.
2. Do the action in the **Do this** column. Compare the screen with the **You should see** column.
3. Tick **Pass** or **Fail** (replace `☐` with `☑`).
4. On a Fail, write the step number in the **Defects** table at the end and keep going. Do not stop to fix anything.
5. Each section says how long it takes. Take a break between sections.

Quick legend:

- **Tap** means click on a computer or tap on a phone.
- A name in bold (**Sam**) is a button on the Sign in as page.
- `grey code` is something to type or open exactly as written.

## Section 0. Start (5 minutes)

Open Terminal in the project folder and run:

```bash
bash scripts/sandbox.sh
```

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| 0.1 | Open `http://localhost:8771/sandbox/` | A page with test people, each with a **Sign in as** button | ☐ | ☐ |
| 0.2 | Look at the top of any page | A yellow banner: "Test site: made-up people" | ☐ | ☐ |
| 0.3 | Tap **Reset**, type `reset`, press the button | "The made-up world was rebuilt" and you are signed out | ☐ | ☐ |
| 0.4 | Tap **Outbox** | A list of emails (it may be empty). None goes to a real address | ☐ | ☐ |

Use **Reset** again whenever a section says "right after a Reset".

## Section A. Volunteer (25 minutes)

### A1. A brand new volunteer (Nora)

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| A1.1 | Sign in as **Nora** | Member home. No fruit yet, no verified hours | ☐ | ☐ |
| A1.2 | Tap **Hours** | One entry waiting for a nonprofit to verify (Weeding at Riverside Garden Collective) | ☐ | ☐ |
| A1.3 | Tap **Explore**, then a volunteer day in Austin | The day shows its roles and places left. Nora is already signed up for "Sort and pack donations" | ☐ | ☐ |
| A1.4 | Tap **Inbox** | A welcome message from Gus Gardener | ☐ | ☐ |
| A1.5 | Tap **Quests** | First steps listed, none completed | ☐ | ☐ |
| A1.6 | Open `/en/u/sam-seasoned/` | Sam's name, level and Contributions. No Skills and no Endorsements | ☐ | ☐ |
| A1.7 | Account menu, then **Connections** | "Waiting for your answer" names Finn Fresh | ☐ | ☐ |
| A1.8 | Tap **Accept** beside Finn | "You are now connected." Finn moves to Your connections | ☐ | ☐ |

### A2. A fresh volunteer (Finn)

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| A2.1 | Sign in as **Finn** | Welcome card "Three steps to your first verified hour" with the guide waving | ☐ | ☐ |
| A2.2 | Tap **Hours** | "No hours yet" with the guide pointing | ☐ | ☐ |
| A2.3 | Open `/en/find/?from=2031-01-01&to=2031-01-02` | "No opportunity matches all your filters yet" | ☐ | ☐ |
| A2.4 | Tap **Profile** | "Choose who sees your profile" and "Now: only you see your profile." | ☐ | ☐ |
| A2.5 | Tap "Use the suggested setup" | Name, Photo and Level read Connections. Every other part reads Only me | ☐ | ☐ |
| A2.6 | Settings, then **Privacy settings** | Every part with its chip, "Every part at once", and People you may have met (Off) | ☐ | ☐ |

### A3. A seasoned volunteer (Sam)

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| A3.1 | Sign in as **Sam** | Member home, level 16, 1,280 verified hours, Active membership | ☐ | ☐ |
| A3.2 | Tap **Member card** | A card number and a QR code | ☐ | ☐ |
| A3.3 | Tap **Rewards** | Sunrise Cafe shows a volunteer discount. One past redemption is listed | ☐ | ☐ |
| A3.4 | Tap **Reviews** | Sam's five-star review of Harvest Table Food Bank, with the food bank's reply | ☐ | ☐ |
| A3.5 | Tap **Profile** | An endorsement from Cora Coordinator | ☐ | ☐ |
| A3.6 | Tap "Open the page as others see it" | "This is how others see your profile." No Contributions, Skills or Endorsements | ☐ | ☐ |
| A3.7 | Sign out, open `/en/u/sam-seasoned/` | The same as A3.6, without the note | ☐ | ☐ |
| A3.8 | Sign in as **Sam** again, open member home | A banner "You reached Pear level" with the guide cheering | ☐ | ☐ |

### A4. Claim a reward and show a voucher (Sam, then Bea)

Do **Reset** first. Then open **Clock** and run `allocate_benefits`.

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| A4.1 | As **Sam**, tap **Rewards**, then "See the offers" | The offers wall: logo chips such as Corner Bookshop and Lakeside Inn | ☐ | ☐ |
| A4.2 | Tap the chip of Sunrise Cafe, then **Claim** | A "Ready to use" card with a **Show the voucher** button | ☐ | ☐ |
| A4.3 | Tap **Show the voucher** | The offer name, a QR code and the line "Show this at the counter by ..." | ☐ | ☐ |
| A4.4 | Copy the code (open "Show the code instead") | A readable code | ☐ | ☐ |
| A4.5 | Sign in as **Bea**, tap **Offers**, then **Record a voucher** | A box to paste a code | ☐ | ☐ |
| A4.6 | Paste the code, press **Check the voucher** | "Valid voucher" with the offer. No name or email of the member | ☐ | ☐ |
| A4.7 | Press **Record as used** | "Recorded as used: ..." | ☐ | ☐ |
| A4.8 | Paste the same code again | "Already used" | ☐ | ☐ |
| A4.9 | Change one letter of a code and paste it | "Not a valid voucher" | ☐ | ☐ |

## Section B. Organization (nonprofit) (15 minutes)

Sign in as **Cora** (Harvest Table Food Bank).

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| B.1 | Sign in as **Cora** | The food bank's dashboard | ☐ | ☐ |
| B.2 | Tap **Verify** | Maya Park's pending entry (Serving lunch) | ☐ | ☐ |
| B.3 | Verify the entry | It leaves the queue and counts for Maya | ☐ | ☐ |
| B.4 | Open **Outbox** | A notice email to Maya (if she has email notices on) | ☐ | ☐ |
| B.5 | Tap **Events** | Two upcoming days with roles and one past day | ☐ | ☐ |
| B.6 | Add a role to "Serve lunch" | The role appears on the public page of the day | ☐ | ☐ |
| B.7 | Tap **Volunteers** | Sam, Maya and Nora listed with their days | ☐ | ☐ |
| B.8 | Add a tag and a private note | Both are saved | ☐ | ☐ |
| B.9 | Tap the organization's reviews | Sam's review, with the reply already there | ☐ | ☐ |
| B.10 | Open `/en/u/sam-seasoned/` | Sam's name, level, Contributions and Skills. No Endorsements | ☐ | ☐ |

Community Pool nomination (right after a Reset):

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| B.11 | As **Cora**, **Volunteers**, then "Nominate members for the Community Pool" | A page saying no reason is stored | ☐ | ☐ |
| B.12 | Type `seasoned.volunteer@example.com`, press Send the request | "Request sent. If a member uses that address, they will see it ..." | ☐ | ☐ |
| B.13 | Type `nobody@example.com`, press Send the request | The same sentence | ☐ | ☐ |
| B.14 | As **Sam**, tap **Rewards** | "Harvest Table Food Bank would like to nominate you", with Accept and No thanks | ☐ | ☐ |

## Section C. Business (15 minutes)

Sign in as **Bea** (Sunrise Cafe). Do **Reset** first.

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| C.1 | Sign in as **Bea** | The cafe's dashboard (a business) | ☐ | ☐ |
| C.2 | Tap **Offers** | The pledge is live. Under it, Your offers lists "Free coffee and a pastry" (Approved) and "20% off a catering order" (Waiting for staff) | ☐ | ☐ |
| C.3 | Press **List an offer**, fill in made-up values, press Send to staff | "Sent to staff: ..." and the offer listed as Waiting for staff | ☐ | ☐ |
| C.4 | Press **Withdraw** on the new offer | "Withdrawn: ..." and the button is gone | ☐ | ☐ |
| C.5 | Tap **Scan** | The scan page opens | ☐ | ☐ |
| C.6 | Tap **Team**, invite an address, open **Outbox** | The invitation email is in the Outbox | ☐ | ☐ |
| C.7 | Dashboard, then "Logo and banner". Choose a picture and press Save without ticking the box | Your browser asks you to tick the box | ☐ | ☐ |
| C.8 | Tick "I have the right to show this picture" and save | "Your picture is saved." and the picture shown | ☐ | ☐ |
| C.9 | Press "See how your public page looks" | The logo, the label Supporter, the discount, and "More businesses that give back" | ☐ | ☐ |
| C.10 | Tap "Window sticker", open the print preview | Only the sticker prints, with a QR code and no menu or footer | ☐ | ☐ |
| C.11 | Sign out, open `/en/give-back/` | Chips "All areas", "New York City (2)", "Chicago (1)" and the shops under them | ☐ | ☐ |
| C.12 | Tap "Growth numbers" (as **Bea**) | "Only your team sees this". A count under 10 reads "Fewer than 10" | ☐ | ☐ |

## Section D. Company lead and staff (10 minutes)

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| D.1 | Sign in as **Leo**, open the job openings | Three openings (full-time, internship, remote contract) | ☐ | ☐ |
| D.2 | Close one opening, then open `/en/jobs/` signed out | The closed opening is gone. The rest link out to the organization's own page | ☐ | ☐ |
| D.3 | As **Leo**, open `/en/u/sam-seasoned/` | Only Sam's name and level, and "Asked to connect" | ☐ | ☐ |
| D.4 | Sign in as **Sol** (staff), open `/en/admin/` | The admin opens | ☐ | ☐ |
| D.5 | Open the measures page | Measures per launch metro | ☐ | ☐ |
| D.6 | Open the review queue, hide the reported review | It leaves the public page | ☐ | ☐ |
| D.7 | Open `/en/admin/benefits/offer/`, approve the catering offer | "Approved: 1" | ☐ | ☐ |
| D.8 | As **Sol**, open `/en/u/sam-seasoned/` | Only Sam's name and level: staff have no back door | ☐ | ☐ |

## Section E. Israel and Hebrew (10 minutes)

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| E.1 | Sign in as **Dana** | Member home in Hebrew, right to left | ☐ | ☐ |
| E.2 | Press Israel (ישראל) in the footer, open Rewards (הטבות) | For you says two offers are open to you | ☐ | ☐ |
| E.3 | Press its button | The offers wall, chips starting from the right, values in shekels (₪) | ☐ | ☐ |
| E.4 | Tap a chip, then **Claim** | A "Ready to use" card | ☐ | ☐ |
| E.5 | Open the wall again | No chip, and "You have used this month's claims" | ☐ | ☐ |
| E.6 | Open `/he/` | The Hebrew page reads right to left. A string with no translation yet shows in English (this is expected) | ☐ | ☐ |
| E.7 | Switch the country back to the United States with the footer's country switch | Only American days, offers and organizations. No Israeli ones | ☐ | ☐ |

## Section F. Email and the daily jobs (5 minutes)

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| F.1 | Open **Clock**, run `remind_days` | A line "N days, N reminders" | ☐ | ☐ |
| F.2 | Open **Outbox** | Reminder emails, if any. None leaves the Mac | ☐ | ☐ |
| F.3 | Sign out, ask for a sign-in code at Log in with `new.volunteer@example.com` | The code email is in the Outbox | ☐ | ☐ |

## Section H. Free items and a discount total (10 minutes)

Do **Reset** first. Both features are switched on in the sandbox only. The full steps are in `docs/TESTING.md` under "Free items and services (BZ5)" and "A discount total (BZ7)".

| # | Do this | You should see | Pass | Fail |
| --- | --- | --- | --- | --- |
| H.1 | As **Bea**, dashboard, **Giving pledges**, **Make a pledge**. Choose Item, title "Free tote bag", 12 units, sizes Small 5 and Large 7, then Save and **Send to staff** | The pledge listed, first as a draft, then waiting for staff | ☐ | ☐ |
| H.2 | As **Sol**, open `/en/admin/giving/givingpledge/`, select the pledge, run the approve action | "Approved" | ☐ | ☐ |
| H.3 | As **Sam**, open `/en/rewards/free/`, choose Large, press **Claim** | "Free tote bag" with a Size list; after Claim, the voucher under **Rewards** shows "Large" | ☐ | ☐ |
| H.4 | Open `/en/rewards/free/` again | "You claimed this" | ☐ | ☐ |
| H.5 | As **Bea**, make a pledge of kind "A discount total": total 5000, extra discount 10, most for one member 50. Save, **Send to staff**; as **Sol** approve it | The cafe's public page says "Up to $5,000 in member discounts" and "Stated by the business". No recorded figure | ☐ | ☐ |
| H.6 | As **Bea**, open **Giving pledges** | "Recorded so far: Fewer than 10" (the sandbox has fewer than 10 scanning members) | ☐ | ☐ |

Not built yet: the teen volunteer (age 16). No slice stores an age, so `/sandbox/` shows a grey note instead of a person. Skip it; it is not a defect.

## Section G. The 375 pixel phone pass (15 minutes)

Most volunteers use a phone. Test the narrow screen once, on the pages that matter most.

How to get a 375 pixel screen on this Mac:

1. Open the sandbox in Chrome.
2. Press `Cmd+Option+I` to open the developer tools, then `Cmd+Shift+M` for the device toolbar.
3. Choose **Responsive** and type `375` in the width box.
4. Reload the page.

For every page below, check the same three things: nothing scrolls sideways, text is not cut off, and every button can be tapped with a thumb.

| # | Open this (signed in as the person shown) | Pass | Fail |
| --- | --- | --- | --- |
| G.1 | `/sandbox/` | ☐ | ☐ |
| G.2 | Member home (**Finn**, with the welcome card) | ☐ | ☐ |
| G.3 | **Explore** and one volunteer day (**Nora**) | ☐ | ☐ |
| G.4 | **Rewards** and the offers wall (**Sam**) | ☐ | ☐ |
| G.5 | The voucher page, QR code visible, nothing sideways (**Sam**) | ☐ | ☐ |
| G.6 | Profile (**Sam**) | ☐ | ☐ |
| G.7 | Dashboard and **Verify** (**Cora**) | ☐ | ☐ |
| G.8 | **Offers** and the window sticker (**Bea**) | ☐ | ☐ |
| G.9 | `/en/give-back/` (signed out) | ☐ | ☐ |
| G.10 | `/he/home/` right to left (**Finn**) | ☐ | ☐ |
| G.11 | Sign in as **Sam**: bottom bar and language menu | ☐ | ☐ |
| G.12 | `/en/rewards/free/` after the Section H steps (**Sam**) | ☐ | ☐ |

Optional, for a developer: `uv run python scripts/shot.py --base http://localhost:8771 --cookie sessionid=<value> --widths 375 <paths>` prints "sideways scroll: no" for each page.

## Defects (write one line per Fail)

| Step # | Person | What you saw instead | How bad (1 blocks launch, 2 annoying, 3 cosmetic) |
| --- | --- | --- | --- |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |

## Score and sign-off

| Section | Steps passed | Steps failed |
| --- | --- | --- |
| 0 Start |  |  |
| A Volunteer |  |  |
| B Organization |  |  |
| C Business |  |  |
| D Company and staff |  |  |
| E Israel and Hebrew |  |  |
| F Email and jobs |  |  |
| H Free items and discount total |  |  |
| G Phone pass (375 px) |  |  |

- ☐ I ran every section and listed every Fail above.
- ☐ No defect of level 1 remains open.
- ☐ I record the sign-off for RH1 in `docs/TESTING.md`.

Tester: ______________________ Date: ______________________

Notes:

- The sandbox shows every held feature switched on. The real site does not: `docs/SWITCHES.md` lists each switch and its state. This script does not decide any switch. `docs/LEGAL-ROUTING.md` lists the questions that belong to Omer Hanegbi or Omri Siri.
- Parts not covered here (Community Goals, Crews, Recaps, Journal, Credentials, Hebrew pages beyond the basics, Paper cards) are in `docs/TESTING.md`. Add them to a second round if you want them signed off too.
