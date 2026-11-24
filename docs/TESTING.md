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
12. Open Connections. Expected: Leo Lead's request waits for your answer; under Your connections, Nora Newcomer and "A Better Volunteer" (Cora keeps her name to herself); the list Food bank crew holds 1 person.
13. Open Food bank crew, tick Nora and tap "Save the list". Then sign in as Nora and open `/en/u/sam-seasoned/`. Expected: Skills now shows, because Sam shares it with Food bank crew.
14. As Sam, open Profile, tap the pencil and open the Endorsements chip. Expected: Only me is chosen; Chosen connections (with a box for Food bank crew), Connections and Public are offered.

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
5. Open `/en/admin/benefits/offer/` (benefit engine, G4a). Expected: three made-up offers: Sunrise Cafe's "Free coffee and a pastry" and קפה אביב's offer approved, and Sunrise Cafe's "20% off a catering order" waiting for staff. Tick the waiting one, choose "Approve the selected offers that wait for staff" and press Go. Expected: "Approved: 1"; the next Clock run also releases its first unit.
6. Open `/en/u/sam-seasoned/`. Expected: only Sam's name and level: staff have no back door to a member's page.
7. Open `/en/styleguide/`. Expected: each of the four panels has a row of the four guide poses (wave, cheer, think, point); in the two right-to-left panels they face left, with the Americas on the globe and the letters BV not mirrored.

## Hebrew and right to left
1. Sign in as anyone at `/sandbox/`, then open `/he/`.
2. Open Explore in Hebrew. Expected: the Israeli days (the Tel Aviv food bank) laid out right to left; a string with no Hebrew translation yet shows in English.
3. Sign in as Finn Fresh and open `/he/home/`. Expected: the welcome card right to left with the guide on the right, facing left towards the text, the globe still showing the Americas the right way round and the letters BV reading normally.

## The clock and the Outbox
1. Open Clock and run `remind_days`. Expected: "N days, N reminders" and "N days, N confirmations"; open the Outbox. Expected: reminder emails for tomorrow's days, if any.
2. Run `notify_openings`. Expected: "N notices" and "N find digests".
3. Ask for a sign-in code at Log in with `new.volunteer@example.com`. Expected: the code email is in the Outbox, and no email reaches any real address.
4. Before approving the catering offer, run `allocate_benefits` (G5). Expected: "Expired 0, returned 0, released 4, held 2." and "Ledger replay matches every offer." Run it again. Expected: "released 0, held 0" (one release a day, one unit per member). As Sol, open `/en/admin/benefits/reservation/`. Expected: one unit held for Sam Seasoned and one for Maya Park at Sunrise Cafe, each expiring 72 hours after the run; the Israeli cafe holds none, because no Israeli test person is Active yet.
