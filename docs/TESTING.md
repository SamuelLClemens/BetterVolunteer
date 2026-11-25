# The owner's test list (the sandbox)

Run the sandbox on this Mac with `bash scripts/sandbox.sh` and open http://localhost:8771/sandbox/ (the private test website of slice SB1b will use the same pages). Everyone in it is made up. Each section below is one test person: tap **Sign in as** on `/sandbox/`, then follow the numbered steps and compare with the expected result. A later slice adds its own lines at the end of the person it concerns (and a new person when it needs one), then checks them itself at 375 px with `scripts/shot.py`.

Tools on every sandbox page: **Sign in as** (also a private link for each person), **Outbox** (every email the site would send; none leaves), **Clock** (run the daily jobs now), **Reset** (rebuild the made-up world; type the word reset). The yellow banner says "Test site: made-up people".

## Before you start
1. Open `/sandbox/`. Expected: the test people, each with a button and a private link, and a grey note that the teen volunteer is not built yet (slice PV1).
2. Open Reset, type `reset` and press the button. Expected: "The made-up world was rebuilt" and you are signed out.

## New volunteer (Nora Newcomer)
1. Sign in as Nora. Expected: member home; no fruit yet and no verified hours.
2. Open Hours. Expected: one entry waiting for a nonprofit to verify (Weeding at Riverside Garden Collective).
3. Open Explore, then a volunteer day in Austin. Expected: the day shows its roles and places left; Nora is already signed up for "Sort and pack donations".
4. Open Inbox. Expected: a welcome message from Gus Gardener.
5. Open Quests. Expected: first steps listed, nothing completed.
6. Open `/en/u/sam-seasoned/`. Expected: Sam's name and level, and his Contributions (Nora is his connection); no Skills and no Endorsements.
7. Open the account menu, then Connections. Expected: "Waiting for your answer" names Finn Fresh (a request shows the asker's name); Sam Seasoned is under Your connections.
8. Tap Accept beside Finn. Expected: "You are now connected." Finn moves to Your connections as "A Better Volunteer": Finn has not chosen who sees his name.

## Fresh volunteer (Finn Fresh)
Finn has nothing yet: no hours and no days joined. The guide (slice TR2) is the figure in a red cape with the Earth for a head; it is named Better Volunteer.
1. Sign in as Finn. Expected: member home with the welcome card "Three steps to your first verified hour" and the guide waving beside its title; no fruit yet.
2. Open Hours. Expected: "No hours yet", with the guide pointing, above a link to a volunteer day.
3. Open `/en/find/?from=2031-01-01&to=2031-01-02` (no day matches). Expected: "No opportunity matches all your filters yet", with the guide pointing above it.
4. The 404 page (the guide thinking, with a red question mark above "We cannot find that page") cannot be opened here: the local sandbox runs with `DEBUG` on and shows Django's own error page for `/en/no-such-page/`. `apps/mascot/tests/test_replaceable.py` proves it, and the private test website (SB1b) will show it.
5. Turn on Reduce motion in the Mac's Accessibility settings (Display) and reload step 1. Expected: the guide stands still. With Reduce motion off it floats gently up and down.
6. Open Profile. Expected: on top, "Choose who sees your profile" with "Now: only you see your profile." Tap "Use the suggested setup". Expected: under "Who can see each part", Name, Photo and Level and thermometer read Connections and every other part Only me.
7. Tap the pencil in the corner of the card. Expected: "Edit mode" and a chip on every part. Open the Contributions chip, choose Public and Save. Expected: you are back at Contributions and its chip reads Public. Tap Done.
8. Open Settings, then Privacy settings. Expected: every part with its chip, "Every part at once", and Connections, Your lists, People you may have met (Off) and Messages. Without JavaScript (turn it off in the browser) the chips still open and save.

## Seasoned volunteer (Sam Seasoned)
1. Sign in as Sam. Expected: member home with a high fruit level (level 16, 1,280 verified hours) and Active membership.
2. Open Member card. Expected: a card number and a QR code.
3. Open Rewards (Perks). Expected: Sunrise Cafe shows a volunteer discount; one past redemption is listed.
4. Open Reviews. Expected: Sam's five-star review of Harvest Table Food Bank with the food bank's reply.
5. Open Profile. Expected: an endorsement from Cora Coordinator for Reliable and Teamwork.
6. Open Quests and Passport. Expected: causes Food, Housing and Education followed; verified hours move the quests.
7. Open Inbox. Expected: a thread with Cora about the Saturday crew.
8. Open Profile. Expected: everything on your own page, Contributions, Skills and Endorsements included; under "Who can see each part", Name, Photo, Banner, Level and thermometer and Badges read Public, Contributions Connections, Skills "Chosen: Food bank crew" and Endorsements Only me.
9. Tap "Open the page as others see it". Expected: "This is how others see your profile." with the name and level, and no Contributions, Skills or Endorsements (what a visitor sees).
10. Sign out and open `/en/u/sam-seasoned/`. Expected: the same as step 9, without the note.
11. Sign in as Sam again and open the member home. Expected: a banner "You reached Pear level" with the guide cheering (it shows for 14 days after Reset). Tap "See what you unlocked". Expected: the level-up page with a large cheering guide.
12. Right after a Reset, before the Clock has run, open Rewards. Expected: under Donate my benefits, a For you section that says "4 offers are open to you", with a See the offers button (the seed released the first units of the new shops' offers; the cafes' older offers wait for the Clock). The Donate card now says "Offers are open: see For you below." instead of "Businesses have not listed any benefits yet".
13. Press See the offers. Expected: the offers wall with four logo chips, two across on a phone: Corner Bookshop, Lakeside Inn, Riverbend Community Wholefoods and Bakery Cooperative (the long name wraps inside its chip) and Bike Fix. Each shows a round letter, the business's name, the offer and its value. It is a name, not a logo: businesses have no logo until slice BZ1. Not on the wall: the Spring tune-up (it starts in 40 days), the gift card (it waits for staff) and the Israeli offers.
14. Tap Corner Bookshop. Expected: a sheet rises from the bottom with the kind (Item), the value ($12), the use-by day, the terms, Claim and Close. Tap Claim. Expected: Rewards opens at For you with "Claimed: A free paperback of your choice at Corner Bookshop. Show it at the counter by ...", and a "Ready to use" card with the terms. (There is no scan code yet: vouchers at the counter arrive with slice D3.)
15. Open the wall again and claim the other three. Expected: each claim returns to Rewards with its card; after the fourth claim the wall says "You have used this month's claims" (level 16 allows four a month).
16. Open Connections. Expected: Leo Lead's request waits for your answer; under Your connections, Nora Newcomer and "A Better Volunteer" (Cora keeps her name to herself); the list Food bank crew holds 1 person.
17. Open Food bank crew, tick Nora and tap "Save the list". Then sign in as Nora and open `/en/u/sam-seasoned/`. Expected: Skills now shows, because Sam shares it with Food bank crew.
18. As Sam, open Profile, tap the pencil and open the Endorsements chip. Expected: Only me is chosen; Chosen connections (with a box for Food bank crew), Connections and Public are offered.

## Teen volunteer, 16
Not built yet: it arrives with slice PV1 (the age band). No lines until then.

## Nonprofit coordinator (Cora Coordinator, Harvest Table Food Bank)
1. Sign in as Cora. Expected: the food bank's dashboard.
2. Open Verify. Expected: Maya Park's pending entry (Serving lunch); verify it. Expected: it leaves the queue and counts for Maya.
3. Open Events. Expected: two upcoming days with roles and one past day; add a role to "Serve lunch". Expected: the role appears on the public page of the day.
4. Open Volunteers. Expected: Sam, Maya and Nora listed with their days; add a tag and a private note. Expected: both are saved.
5. Open the organisation's reviews. Expected: Sam's review, with the reply already there.
6. Open the Outbox after step 2. Expected: a notice email to Maya if she has email notices on.
7. Open `/en/u/sam-seasoned/`. Expected: Sam's name, level, Contributions and Skills (Cora is his connection and on his list Food bank crew); no Endorsements. Then open Volunteers and Sam. Expected: Teamwork among his skills.

## Business owner (Bea Brewer, Sunrise Cafe)
1. Sign in as Bea. Expected: the cafe's dashboard (a business).
2. Open Offers. Expected: the pledge is live with the base discount.
3. Open Scan. Expected: the scan page opens (a card from Sam's Member card is accepted once).
4. Open Team. Expected: Bea is the only owner; invite an address and open the Outbox. Expected: the invitation email is in the Outbox.
5. Open `/en/u/sam-seasoned/`. Expected: only Sam's name and level: running a business opens nothing more.
6. Open Offers again and look below the pledge. Expected: Your offers lists the cafe's two offers, "Free coffee and a pastry" (Approved) and "20% off a catering order" (Waiting for staff), each with a Withdraw button, and a List an offer button. No number says how many members claimed: the growth numbers on the cafe's own page (see Growth numbers and sponsored items) hold them, each hidden under 10 people.
7. Press List an offer, fill in a made-up offer (a title, 10 units, a value, a last day two weeks away, terms) and press Send to staff. Expected: back on Offers with "Sent to staff: ...", and the new offer listed as Waiting for staff. Leave the last day empty or put it before the first day. Expected: the form shows the reason next to the field and makes no offer.
8. Press Withdraw on the new offer. Expected: "Withdrawn: ...", the state is Withdrawn and the button is gone.

## Company lead (Leo Lead, Open Doors Careers)
1. Sign in as Leo. Expected: the dashboard of Open Doors Careers.
2. Open the organisation's job openings. Expected: three openings (full-time, internship, and a remote contract).
3. Close one opening. Expected: it leaves the public Jobs page.
4. Open `/en/jobs/` signed out. Expected: the remaining openings, each linking out to the organisation's own page.
5. Sign in as Leo again and open `/en/u/sam-seasoned/`. Expected: only Sam's name and level: Leo asked Sam to connect, and a request is not a connection. Where the Ask to connect button would be: "Asked to connect".
6. Open Connections. Expected: under "Requests you sent", Sam Seasoned with Withdraw.

## Staff moderator (Sol Moderator)
1. Sign in as Sol. Expected: member home; the admin at `/en/admin/` opens (staff).
2. Open the measures page. Expected: the section 13 measures per launch metro.
3. Open the review queue for reports. Expected: a reported review (Maya's rude review of Riverside Garden Collective) and a reported message; hide the review. Expected: it leaves the public page.
4. Open Registrations (claims review). Expected: no waiting registration (every made-up organisation is approved).
5. Open `/en/admin/benefits/offer/` (benefit engine, G4a). Expected: eleven made-up offers (G4 added eight). Nine are approved; two wait for staff: Sunrise Cafe's "20% off a catering order" and Corner Bookshop's gift card. Tick the catering one, choose "Approve the selected offers that wait for staff" and press Go. Expected: "Approved: 1"; the next Clock run also releases its first unit. An offer Bea lists in her step 7 shows here too, and an approved one reaches the wall (Sam's step 13) once the Clock releases its units.
6. Open `/en/u/sam-seasoned/`. Expected: only Sam's name and level: staff have no back door to a member's page.
7. Open `/en/styleguide/`. Expected: each of the four panels has a row of the four guide poses (wave, cheer, think, point); in the two right-to-left panels they face left, with the Americas on the globe and the letters BV not mirrored.

## Israeli volunteer (Dana Cohen)
Dana has 12 verified hours at the Tel Aviv food bank: Active, level 1, one claim a month. Her pages are in Hebrew, right to left; a string with no Hebrew translation yet (every new offers string) shows in English.
1. Sign in as Dana. Expected: member home in Hebrew, right to left.
2. Press Israel (ישראל) in the footer's country switch, then open Rewards (הטבות) right after a Reset. Expected: under Donate my benefits, For you says two offers are open to you; press its button. Expected: the offers wall with two chips starting from the right, מאפיית הנמל and חנות הספרים של רוני, each with its first Hebrew letter in a round mark and its value in shekels (₪).
3. Tap a chip. Expected: a sheet with the kind, the value, the use-by day in Hebrew and the terms, laid out right to left. Tap Claim. Expected: Rewards opens at For you with a "Ready to use" card.
4. Open the wall again. Expected: no chip, and "You have used this month's claims" (level 1 allows one a month).

## Community Pool (G6)
Right after a Reset, with the Clock not yet run. Harvest Table Food Bank is a referral partner; Cora owns it.
1. Sign in as Cora and open Volunteers. Expected: a link "Nominate members for the Community Pool". Open it. Expected: a page saying a member who accepts has first access to donated benefits for about six months, and that no reason is stored.
2. Type `seasoned.volunteer@example.com` and press Send the request. Expected: "Request sent. If a member uses that address, they will see it on their Rewards page and choose whether to accept." Send `nobody@example.com`. Expected: the same sentence, and "1 request is waiting for an answer."
3. Sign in as Sam and open Rewards. Expected: under the Donate card, "Harvest Table Food Bank would like to nominate you", the words "never a reason", and Accept and No thanks. Press Accept. Expected: "Accepted. You have first access to the Community Pool until" a date about six months away, and a card "Nominated by Harvest Table Food Bank" with Stop this.
4. Open Clock and run `allocate_benefits`, then as Sam open the offers wall and tap a chip. Expected: the sheet shows Claim, Donate and Close, and a line saying a donated benefit goes to the Community Pool. Press Donate. Expected: Rewards opens at the Donate card with "Donated: ... Thank you." and, under it, "Your donations: 1 donated benefit is waiting in the Community Pool."
5. Run `allocate_benefits` again. Expected: "Held 0 from the Community Pool." (Sam never gets a unit he gave; Maya Park, the only other Active member in the United States, already holds a unit of that offer, and Dana lives in Israel) and "Ledger replay matches every offer."
6. As Cora open the nomination page again. Expected: under Members who accepted, "Sam Seasoned" with "First access until" and no email address. Press End. Expected: "Ended."; as Sam, Rewards no longer shows the card "Nominated by Harvest Table Food Bank".
7. As Cora ask again for `seasoned.volunteer@example.com`, then as Sam press No thanks on the new card. Expected: "Declined. Harvest Table Food Bank will not ask again."; ask a third time as Cora. Expected: the same "Request sent" sentence, and Sam sees no new card.
The hand-over of a donated unit to a nominated member, and the saved Donate my benefits choice, need a second member who can receive a unit: the sandbox has none, so `apps/benefits/tests/test_pool_priority.py` and `test_pool_donate.py` prove them.

## Business page, directory and sticker (BZ1)
Right after a Reset. Sunrise Cafe (Bea's) has a pledge and no picture. The wall's shops have pledges and made-up logos: Corner Bookshop is a Champion (a year old, 30 neighbours, an approved offer), Bike Fix and Brooklyn Bagel Works are Partners (10 neighbours each), the rest Supporters. Brooklyn Bagel Works, Harbor Books and Windy City Pizza stand in launch metros; the others are in Austin (no listed metro) or Tel Aviv.
1. Sign in as Bea and open the dashboard. Expected: under About your business, the links "Logo and banner" and "Window sticker".
2. Open Logo and banner. Choose a picture and press Save the picture without ticking the box. Expected: your browser asks you to tick it. Tick "I have the right to show this picture" and save. Expected: "Your picture is saved." and the picture shown. Add a wide picture as the banner the same way.
3. Open Your page (page settings). Expected: "Public contact email" and "Public phone number". Fill them (`hello@example.com`, `+1 512 555 0100`) and press Save. Expected: "Your page was saved."
4. Press "See how your public page looks". Expected: the logo above the word Business with the label Supporter, the banner, "How this business thanks volunteers" with the discount, Contact and Phone under Details, and "More businesses that give back" (Austin is in no listed metro, so it leads to all areas).
5. Open Window sticker. Expected: a sticker with the Better Volunteer figure, "Sunrise Cafe" and its logo, Supporter, "We thank volunteers", the discount, a QR code and the page address. Open the browser's print preview. Expected: only the sticker prints, with no menu or footer.
6. Sign out and open `/en/give-back/`. Expected: the chips "All areas", "New York City (2)" and "Chicago (1)"; the Brooklyn shops under New York City (Brooklyn Bagel Works with Partner first); under Other places, Corner Bookshop (Champion), Bike Fix (Partner), then the Supporters by name, Sunrise Cafe with Bea's logo among them; a shop with no logo shows a round letter. Press the New York City chip. Expected: only those two shops.
7. Open Perks near me. Expected: a button "Businesses that give back" beside the member card button.
8. Switch the country to Israel in the footer and open the directory. Expected: Tel Aviv-Yafo with the two Israeli shops, right to left, one with a logo and one with a round mark; no American shop.
9. Sign in as Sam and open the offers wall. Expected: the chips of Corner Bookshop, Lakeside Inn and Bike Fix show their logos; the cooperative's chip shows a round "R".

## Growth numbers and sponsored items (BZ3)
Right after a Reset, before the Clock has run. Sunrise Cafe (Bea's) has 25 made-up customers: Sam, 15 neighbours who first scanned their card 25 days ago (6 of them again 8 days ago, and the cashier typed a total for 12), and 9 neighbours who first scanned 130 days ago and again 12 days ago. Corner Bookshop sponsors Harvest Table's day "Sort and pack donations" and the GivingTuesday quest; Lakeside Inn's request for "Serve lunch" is a draft.
1. Sign in as Bea and open the dashboard. Expected: under About your business, the links "Logo and banner", "Window sticker" and "Growth numbers".
2. Press "Growth numbers". Expected: the cafe's public page at "Your growth numbers", with "Only your team sees this" and three cards. Volunteer-customers: New 16; Returning "Fewer than 10" in grey (9 people, under the floor); Repeat rate 60%; Visits 31. What the perks cost: Perk cost $12.92; Cost for each visit $0.99. Benefits you released: Units released to members 0, and every other line "Fewer than 10".
3. Press "Download these figures (CSV)". Expected: a file `growth-sunrise-cafe-<date>.csv`; open it in a spreadsheet: the same lines, "Fewer than 10" where the page says so, no name and no email address.
4. Open Clock, run `allocate_benefits`, and reload the page. Expected: Units released to members shows 2; Units held for members and Members reached stay "Fewer than 10" (two members hold a unit of the cafe's offers at most). Sign out and open the same page address. Expected: no "Your growth numbers" for a visitor. Sign in as Sam and open it. Expected: not there either.
5. Sign in as Sol and open `/en/admin/sponsors/sponsoreditem/`. Expected: three lines: Corner Bookshop, a day, "Sort and pack donations" (host agreed, active); Corner Bookshop, a quest, giving-tuesday (active); Lakeside Inn, a day, "Serve lunch" (not agreed, not active). Open the third, tick Host agreed and Active and save. Expected: saved. Open a new line and look for a price. Expected: there is none.
6. Open Harvest Table's page and the day "Serve lunch". Expected: on the day's page, under the head, the chip "Sponsored" and "by Lakeside Inn", linked to that business's page; on Harvest Table's page each of the two days shows its own "Sponsored" line ("by Corner Bookshop" and "by Lakeside Inn").
7. Open Corner Bookshop's public page. Expected: a section "Sponsored by this business" with the day card "Sort and pack donations" and the quest "GivingTuesday", each with its "Sponsored" line.
8. Sign in as Sam and open Quests. Expected: when GivingTuesday is within 30 days, its card shows "Sponsored" and "by Corner Bookshop" under its name; when it is not, the card is not listed (the business's page still lists the quest).
9. Back in the admin, untick Active on the Lakeside Inn line and save. Expected: the "Serve lunch" page shows no sponsor again. Make a new line for Corner Bookshop and "Sort and pack donations", tick Active and save. Expected: an error that it already has a live sponsor, and nothing saved.
The sandbox never turns Sponsored slots on (`ads_enabled`); sponsors of days and quests still show here because the sandbox waives that one switch (owner question 171). Members under 18 and ad-free members never see a sponsor: the sandbox has neither, so `apps/sponsors/tests/test_sponsored_pages.py` proves both. A figure with 10 or more members behind a ledger line needs 10 Active members who claimed units, which the sandbox lacks, so `apps/bizpage/tests/test_growth.py` proves it.

## Hebrew and right to left
1. Sign in as anyone at `/sandbox/`, then open `/he/`.
2. Open Explore in Hebrew. Expected: the Israeli days (the Tel Aviv food bank) laid out right to left; a string with no Hebrew translation yet shows in English.
3. Sign in as Finn Fresh and open `/he/home/`. Expected: the welcome card right to left with the guide on the right, facing left towards the text, the globe still showing the Americas the right way round and the letters BV reading normally.

## The clock and the Outbox
1. Open Clock and run `remind_days`. Expected: "N days, N reminders" and "N days, N confirmations"; open the Outbox. Expected: reminder emails for tomorrow's days, if any.
2. Run `notify_openings`. Expected: "N notices" and "N find digests".
3. Ask for a sign-in code at Log in with `new.volunteer@example.com`. Expected: the code email is in the Outbox, and no email reaches any real address.
4. Before approving the catering offer, run `allocate_benefits` (G5). Expected: "Expired 0, returned 0, released 4, held 6." and "Ledger replay matches every offer." Run it again. Expected: "released 0, held 0" (one release a day, one unit per member and offer). As Sol, open `/en/admin/benefits/reservation/`. Expected: six units held, each expiring 72 hours after the run: four for Sam Seasoned (Sunrise Cafe, Corner Bookshop, Lakeside Inn and Riverbend; his level allows four a month), one for Maya Park at Sunrise Cafe (level 1: one a month) and one for Dana Cohen at קפה אביב.
5. After step 4, sign in as Sam and open Rewards. Expected: For you shows four "Held for you" cards, each with the time it is held until and a Claim button; the offers wall shows the same four first, as chips, and no more offers (all four of his monthly claims are held). Press Claim on one. Expected: it becomes a "Ready to use" card. Sign in as Dana, press Israel and open the wall. Expected: one held chip, קפה ומאפה חינם, and nothing else.
