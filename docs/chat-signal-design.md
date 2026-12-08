# The chat, modelled on Signal (BV-CHAT design 2026-12-08, updated 2026-12-09 by BV-CHAT2)

Design document. Nothing here is built, and no switch changes. Slices BV-CHAT (2026-12-08) and BV-CHAT2 (2026-12-09, Opus, high). Section 6b and section 7 are the plan since the owner's decisions of 2026-12-09; sections 1 to 6 are the study they rest on.

- The owner's words (2026-12-08): "in any of the sites when a chat exists like in better volunteer and with best practices model this all after signal chat the app".
- The week master's reading, which is an interpretation and not the owner's words: the Signal app is the leader to follow, for the chat's privacy and security practice and for how the chat feels to use. Which Signal features are in scope is not decided; section 6 and the owner desk ask.
- Leader rule (`~/.claude/CLAUDE.md` section 10): what was taken from Signal is listed in section 3. Every Signal fact in section 2 has at least three independent sources (all of signal.org, support.signal.org and github.com/signalapp count as one source); a fact with fewer is labelled ESTIMATED with the reasoning.
- Owner decisions already recorded that this design builds on: members join from age 16, with a birth date and a tick box, to be built later (interview of 2026-12-08, L2); there is no lawyer now, the owner decides legal points himself and a consultation happens at the end.

## 1. The chat as it is today (read from the code, `origin/main` at `b3725644`)

### 1.1 Four places where members write to each other

| Path | Code | Switch today | Who writes to whom |
|---|---|---|---|
| Member messages (M2, MS1) | `apps/messaging/` | ON: `enabled` true in `data/messaging.json` (owner's word, 2026-11-11) | A signed-in member with a proved email address writes to a member whose profile they may open (the PV1 rule, `recipient_for` in `services.py`), in the same country. |
| Messages to a nonprofit (M2 follow-ups) | `apps/messaging/queue.py` | ON with member messages | A member writes to a nonprofit's register entry. If nobody has claimed the nonprofit, the text waits in `QueuedMessage` and is released as ordinary messages to each owner and admin once the nonprofit is claimed and approved. |
| Day chat (SO2) | `apps/belonging/chat.py`, `chatviews.py` | OFF: `chat_enabled` false in `data/belonging.json` | The members signed up for one volunteer day, from 48 hours before it starts until it ends; readable 72 hours after the end. |
| Business messages and nonprofit invitations (TL1) | `apps/talent/contact.py` | OFF: both switches false in `data/talent.json` | An approved business's owners and admins write to a member who turned on "Open to work"; a nonprofit's team invites a member to a role. |

Note: `docs/PLAN.md` line 18 still lists "private messaging" under "Not in v1"; member messages were built and switched on later (M2, 2026-11-11). That line is history and is left as it is.

### 1.2 What is stored, and where

All of it is plain text in the country's PostgreSQL database (Neon; one database for the United States leg and one for the Israeli leg, CS1). Nothing is encrypted by the site itself. Whether Neon and Google Cloud Storage encrypt their disks is the providers' own claim and was not checked here: ESTIMATED, and it would not change who can read the rows, because the site's own database login reads them in clear.

| Table | Holds |
|---|---|
| `messaging.Message` | sender, recipient, country, the words (up to 2,000 characters, `max_length`), `delivered` (false when a block or staff's hiding held it), sent time, `read_at` (when the recipient opened it), the nonprofit's name when it was written to a nonprofit |
| `messaging.Draft` | the words a member typed and did not send, one per member and recipient |
| `messaging.Block` | who blocked whom, and when (one table, also used by the day chat and by connections) |
| `messaging.MessageReport` | reporter, message, reason, when, and how staff settled it |
| `messaging.SendDay` | how many sends a member tried on one UTC day |
| `messaging.QueuedMessage` | sender, the nonprofit's country, number and name, the words, when, when released |
| `messaging.SendingLine` | each time staff hid or showed a member's sending, with the reason and the staff member |
| `belonging.ChatMessage` | the day, the author, the words (up to 500 characters), when, and whether staff hid it |
| `belonging.ChatReport` | reporter, message, reason, when, and how staff settled it |

Not stored: the IP address with a message, the device, the browser. The words are never written to the log (test `test_message_text_is_never_logged` in `apps/messaging/tests/test_messaging.py`). Pages travel over HTTPS only, with HSTS for one year (`config/settings/prod.py` lines 27 to 30).

### 1.3 How long it is kept

| What | Kept until |
|---|---|
| Member messages and messages to a nonprofit | Never deleted by the app (`apps/messaging/models.py`: "Nothing here is deleted by the app"). A queued message stays after release, with `released_at` set. |
| A member deletes their account | Messages they received are deleted with the account. Messages they sent stay with the recipient, with the sender's link cleared (`on_delete=SET_NULL`). Their drafts, blocks and send counts go. Their day chat messages go with the account. |
| Drafts | Until the message is sent or the account is deleted. |
| Day chat messages | Deleted 30 days after the chat closes (`chat_keep_days`; `manage.py purge_chat`), so about 33 days after the day ends. A message with an open report stays until staff settle it. |
| Backups | Every table people write to is copied nightly and before each deploy into a private bucket; each copy is kept 90 days, then 7 days of soft delete (`docs/OPS.md`, Backups). So a message that is deleted can still exist in a backup for up to about 97 days. Neon also keeps its own short restore window (`docs/OPS.md` line 50). |

### 1.4 Who can read it

| Reader | What they read |
|---|---|
| The sender and the recipient | Their own sent and received messages, in their own country's lists. A message a block or staff's hiding held is shown to the sender like any other and never to the recipient. |
| Members of a day | The day chat, minus what a blocked member wrote, what staff hid, what a member whose sending staff hid wrote, and what the other age class wrote. |
| Staff, through the site | Only reported words: the admin list of message reports and `/messages/staff/` show the reported message cut to 300 characters; the day chat's report list in the admin shows the reported message. `Message` and `ChatMessage` are not in the admin at all. |
| The server and its operators | Everything. The site's program reads every message to draw the page. Anyone with the database login, the Neon console or read access to the backup bucket reads every message in plain text. |
| Email | The notice of a new message names no sender and carries no words, at most one a day (`apps/messaging/notices.py`). |
| The member's own export | "Download my data" holds the messages they sent and received, their drafts, the members they blocked and their reports, never who blocked them (`apps/messaging/export.py`). |

### 1.5 Report and block

- Block is silent and one-sided: the blocked member is never told; their later messages are saved as not delivered, look sent to them, and never reach the blocker. A block also ends a connection (`apps/audience/signals.py`) and hides the blocked member's day chat messages. Blocking works from a received message, from a public profile, and from a day chat message; `/messages/blocked/` lists blocks with Unblock.
- Report: the recipient picks one of five reasons (`data/messaging.json`; the day chat has its own five) and gets the same thanks whatever happens. Staff read the reported words and choose "Hide this member's sending" (every message they sent, from every recipient, now and later; nothing deleted, the sender not told) or "Reviewed, no action". For the day chat staff can also hide one message. Staff do not see the messages around the reported one.
- Limits: 20 sends a day (every attempt counts, so the cap tells nothing about blocks); the day chat allows 20 an hour, one line, 500 characters and no web address.

### 1.6 Age

- No birth date is stored yet, so the site cannot tell an adult from a minor. The owner decided on 2026-12-08 that members join from 16, with a birth date and a tick box (to be built).
- Member messages have no age rule at all. The day chat has one (`minors_enabled` OFF, adults and minors never see each other), but it reads `is_minor`, which is false for everyone until a birth date exists.

### 1.7 What members are told

- The Privacy page (`apps/pages/templates/pages/privacy.html`) speaks of location at check-in and visit counting only. It says nothing about messages: what is kept, for how long, or that staff read a reported message.
- The block button says the member is not told. The report thanks says "Our team reads the reports we receive."

### 1.8 How it feels to use

- Member messages work like email, not like a conversation: Inbox, Sent and Blocked tabs, the newest 100 messages, one message on its own page, no thread, and no Reply button (to answer, the recipient opens the sender's profile and writes a new message). Plain forms with no JavaScript; a new message shows only after the page is loaded again. The sender sees no delivered or read mark (`read_at` only bolds an unread row for the recipient).
- The day chat is one page with the last 100 messages and a one-line box, also plain forms that need a reload.

## 2. What Signal does (public documentation and independent descriptions)

Read on 2026-12-08. Counting rule: signal.org, support.signal.org and github.com/signalapp together are ONE source. Every page of support.signal.org answered "403 Forbidden" to the research tools that day, so Signal's own help pages were not read; that is why several rows are ESTIMATED. A row reaches "3 sources" only when three independent pages that were actually read agree. Source numbers point to section 9.

### 2.1 Encryption and what the server keeps

| # | Fact | Sources | Count |
|---|---|---|---|
| S1 | The Signal Protocol encrypts every chat from end to end: a key agreement at the start (X3DH, upgraded to the post-quantum PQXDH in September 2023) and the Double Ratchet, which changes keys with every message. | [1] [2] | ESTIMATED (Signal only for PQXDH; the protocol itself is widely described, but no independent page on PQXDH was read) |
| S2 | Since October 2025 a post-quantum ratchet (SPQR) runs beside the Double Ratchet ("Triple Ratchet"); members do nothing. | [3] [4] [5] | 3 (paper [6] only says the Signal team is evaluating a variant, so it is not counted) |
| S3 | End-to-end encryption is on by default for text, media, groups and calls. | [7] | ESTIMATED (one independent page; Signal's help page not readable) |
| S4 | Asked by courts, Signal hands over only two facts per account: when it was created and when it last connected. | [8] [9] [10] [7] | 4 |
| S5 | The server keeps a message only until the recipient's device fetches it; history lives on the devices. | [11] | ESTIMATED (Signal's own specification only) |
| S6 | Sealed sender (2018) hides who sent a message from the server, which sees only the recipient. Researchers showed that over a conversation the sender can still be inferred from timing. | [12] [13] | ESTIMATED (Signal plus one paper that critiques it) |
| S7 | Contact discovery runs inside a hardware enclave, and uploaded contacts are not kept. | [14] [7] | ESTIMATED (Signal for the enclave; EFF only for "not kept") |
| S8 | In private groups the server holds the member list only in encrypted form; it cannot see who is in a group, its name or its picture. | [15] [16] | ESTIMATED (Signal plus the paper by the same designers) |
| S9 | Usernames (2024): a member can be reached without showing a phone number, and there is no directory of usernames. A phone number is still needed to sign up. | [17] [7] [18] [19] | 4 |
| S10 | Signal's terms set the minimum age at 13, higher where a country's law asks for it. | [20] | ESTIMATED (Signal's terms only; a terms page is its own authority) |

### 2.2 Disappearing messages and safety numbers

| # | Fact | Sources | Count |
|---|---|---|---|
| S11 | Disappearing messages: a timer per conversation, from 30 seconds to 4 weeks or a custom time, plus a default timer for new chats in the privacy settings. | [21] [7] | ESTIMATED (two independent pages; Signal's 2016 post gives an older range, 5 seconds to 1 week) |
| S12 | For the recipient the timer starts when they read the message. | [22] [7] | ESTIMATED (two; when it starts for the sender was not confirmed) |
| S13 | A disappearing message can still be photographed or screenshotted by the recipient. | [22] [7] | ESTIMATED (two) |
| S14 | A safety number (60 digits and a QR code) lets two people check, in person or by another channel, that nobody sits between them; Signal warns when it changes. | [7] [21] [23] | ESTIMATED (two independent pages plus Wikipedia, which is weak) |

### 2.3 Strangers, block and report

| # | Fact | Sources | Count |
|---|---|---|---|
| S15 | A first message from someone who is not a contact arrives as a message request: Accept, Delete or Block. | [24] [25] [26] | 3 |
| S16 | Calls from someone not accepted do not ring. | [24] [26] | ESTIMATED (two) |
| S17 | The sender of a request cannot see that it was delivered or read until it is accepted. | none read | ESTIMATED (Signal's help page states it, per a search summary, but the page was not readable) |
| S18 | "Report spam and block" sits on the request screen. It sends Signal only the sender's phone number and a one-time anonymous message number, never the words; Signal acts on that and on sending behaviour. | [27] [28] | ESTIMATED (two; the research brief's "message ID and time" was not confirmed: neither page mentions a time) |

### 2.4 How the conversation screen behaves

| # | Fact | Sources | Count |
|---|---|---|---|
| S19 | Typing indicators and read receipts are each one switch for the whole account, and both work both ways: turn yours off and you no longer see other people's. | [29] [30] | ESTIMATED (one source each) |
| S20 | The disappearing timer is set from the conversation's settings; a "Note to Self" chat exists; each contact's safety number can be opened from the conversation. | [31] [32] | ESTIMATED (two pages, each covering part) |
| S21 | Sent, delivered and read marks, the timer icon in the conversation header and the link preview switch: no read page described them. | none read | ESTIMATED (left out of the gap table's facts; listed only as how the app looks to a user) |

### 2.5 Devices, recovery and backups

| # | Fact | Sources | Count |
|---|---|---|---|
| S22 | Signal has no web (browser) version; computers use the installed Desktop app linked to a phone. Signal has not said why on any page that was read. | [33] | ESTIMATED |
| S23 | Announced in July 2024 (no page read gives the release date): the Desktop app keeps its database key in the computer's own key store (Keychain on a Mac) instead of a plain file. | [34] [35] [36] | 3 |
| S24 | Since January 2025 linking a new Desktop or iPad can carry over the history, encrypted, with only the last 45 days of media. | [37] [38] | ESTIMATED (two) |
| S25 | A Signal PIN recovers the profile, settings and blocked list after a new install; a forgotten PIN cannot be recovered. Messages are not part of it. | [39] [40] | ESTIMATED (two) |
| S26 | Secure Backups (September 2025): free tier of 100 MiB of messages and 45 days of media, a paid tier of 100 GB for US$1.99 a month; a 64-character recovery key that Signal never sees, and without it the backup is lost. | [41] [42] [43] | 3 |

### 2.6 Others, for comparison

| # | Fact | Sources | Count |
|---|---|---|---|
| S27 | WhatsApp, also end to end encrypted, sends the reported message and the messages just before it to WhatsApp in readable form when a user reports. The number five comes from reporting, not from WhatsApp. | [44] [45] | ESTIMATED (WhatsApp's own page was not readable) |
| S28 | Message franking (Facebook Messenger's encrypted chats, 2016) lets a platform check that a reported message was really sent by the named sender, without seeing other messages; the academic work formalised it and found a flaw in one version. | [46] [47] [48] | ESTIMATED (the two papers share authors and the whitepaper's body was not readable, only its outline, so fewer than three independent sources) |

### 2.7 What any website faces (not about Signal)

| # | Fact | Sources | Count |
|---|---|---|---|
| W1 | A website's server sends its program again on every visit, so a broken into or forced server could send changed code to one person; Meta built a browser extension (Code Verify, 2022) to check WhatsApp Web's code for this reason. | [49] [50] [51] [52] | 4 |
| W2 | A browser key marked "not extractable" cannot be copied out, but any script running on the site can still use it to decrypt. | [53] [54] [55] | 3 |
| W3 | Safari deletes a site's stored data, including IndexedDB where keys would live, after 7 days of Safari use without visiting the site; a web app added to the Home Screen keeps its own count. | [56] [57] [58] | 3 |
| W4 | When the browser's stored key is lost (data cleared, new browser, Safari's 7 days) and there is no recovery key or other device, earlier encrypted messages cannot be read again. | [59] [60] [54] | ESTIMATED (two independent sources: [59] and [60] are both from the Matrix and Element project) |

## 3. What was taken from Signal

Taken as the model, if the owner chooses the matching option in section 6 (nothing is built by this document):

- Keep as little as possible on the server, and say plainly what is kept (S4, S5). Signal publishes what it could hand over; the site's Privacy page says nothing about messages today.
- Message requests: a first message from a member you have never written to waits as a request with Accept, Delete and Block, and the sender learns nothing until you accept (S15 to S17).
- Block and report on the same screen as the request (S18). The site's block is already silent, like Signal's.
- A disappearing timer per conversation, with a default for new conversations, and an honest line that the other person can still take a screenshot (S11 to S13).
- A conversation screen: both people's messages in one thread, oldest at the top, a reply box at the bottom; read receipts and typing marks as account-wide switches that work both ways (S19, S20).
- From outside Signal, for the options only: WhatsApp's report that carries recent messages (S27) and message franking (S28).

Not taken, and why:
- Phone numbers, usernames, contact discovery and the enclave (S7, S9): the site finds members by profile, not by phone book.
- Safety numbers (S14), sealed sender (S6), private groups (S8), the PIN and Secure Backups (S25, S26): each only means something once messages are end-to-end encrypted. They come back into scope with options C to F of section 6.
- Signal's minimum age of 13 (S10): the site's own rule is 16 (owner, 2026-12-08).

## 4. Gap table: today against Signal

| Topic | Better Volunteer today (section 1) | Signal (section 2) | Gap |
|---|---|---|---|
| Encryption | HTTPS in transit only; plain text in the database | End to end by default (S1 to S3) | The largest; see sections 5 and 6 |
| Who can read | Sender, recipient, staff for reported words, and anyone with database, console or backup access | Only the two people's devices | Operators and a leak read everything today |
| Kept on the server | Every member message, forever | Only until fetched (S5, ESTIMATED) | No keeping limit for member messages |
| Backups | Every message in nightly copies kept about 97 days | Backups are the member's own, with a key Signal never sees (S26) | Deleted messages live on in backups |
| What could be handed over | Every message and who wrote it | Created and last connected times (S4) | Everything, versus two times |
| Strangers | A first message lands in the Inbox like any other | Message request: Accept, Delete, Block; sender sees nothing (S15 to S17) | No request step |
| Block | Silent, from a message, a profile or the day chat | Silent, from a request or a chat (S18) | Close; Block is missing from a request screen only because there is none |
| Report | Staff read the reported words, cut to 300 characters, without the messages around them | Phone number and a one-time message number, never words (S18, ESTIMATED) | Opposite directions: the site reads more, Signal reads nothing |
| Disappearing messages | None (the day chat deletes 30 days after it closes) | Per-conversation timer (S11) | Missing for member messages |
| Read and typing marks | The recipient sees bold for unread; the sender sees nothing; no typing mark | Account-wide switches, both ways (S19, ESTIMATED) | No sender-side mark and no switch |
| Conversation screen | Email-like Inbox and Sent, one message per page, no Reply button | One thread per person with a reply box (S20) | The largest gap in how it feels |
| New messages arrive | Only on reload | At once | No live update |
| Devices | Any browser, after sign-in; history always there | Phone plus linked desktops; history moves only by linking or backup (S22 to S26) | The site is simpler here, because the server holds everything |
| Checking the other person | Not possible | Safety number (S14) | Only meaningful with encryption |
| Age | No birth date yet; no age rule in member messages; the day chat separates age classes once age exists | 13 and up (S10) | The site has no minors' rule for member messages |
| Messages to an unclaimed nonprofit | Plain text waits in `QueuedMessage` until the nonprofit is claimed | No such case: a message needs a recipient with keys | Under encryption a message cannot be locked for someone who has no key yet; this path would need its own rule |
| Email notice | No sender and no words, at most one a day | Not researched for this document | Already in the same spirit |
| Logs | Words never logged (tested) | Not applicable | Already in the same spirit |
| Telling members | Privacy page silent on messages | Public page of what was handed over (S4) | Missing wording |

## 5. What a website can honestly match, and what it cannot

Signal itself has no browser version (S22). A website that encrypts in the browser can match part of Signal, not all of it.

What a website can match honestly, without encryption in the browser:
- Say plainly, on the Privacy page and beside the report button, what is kept, for how long, and who can read it.
- Keep messages a limited time, and shorten what backups keep (a server rule: members have to trust the site to delete).
- Message requests, block from the request, a disappearing timer, read and typing switches, a conversation screen. All of these are server-side features and work in any browser.

What a website can add with encryption in the browser, and its honest limits:
- It protects against a leak of the database or of a backup, and against staff browsing messages. It does not protect against the site's operator, or anyone who takes over the server, because the server sends the program to the browser on every visit and could send a changed one to one member (W1). Signal avoids this by being an installed app. So the site must never promise "not even we can read your messages" without that limit.
- A key kept in the browser can be marked "not extractable", but any script that runs on the site can still use it (W2). The strict policy that already allows only the site's own scripts (`script-src 'self'`, `config/settings/base.py` line 179) becomes a security wall for the keys, not just good practice.
- Safari deletes a site's stored data after 7 days of Safari use without a visit, unless the site is added to the Home Screen (W3). A member who visits less than weekly on an iPhone would lose their key.
- A lost key (data cleared, a new browser or phone, the 7 days) means earlier messages cannot be read again unless the member kept a recovery key, like Signal's 64-character backup key (W4, S26). Many members would lose history.
- Several devices: each browser needs its own key, and every message would be encrypted once per device of each member; adding a device needs a link step (Signal uses a QR code, S24).
- The chat pages would need JavaScript, which they do not use today. Signal's own library (libsignal) is written in Rust; running it in a browser would mean a WebAssembly build kept in the repository and a new CSP permission (`'wasm-unsafe-eval'`). Whether libsignal builds for the browser was not checked: ESTIMATED.
- What the server does with the words today stops working: the day chat's no-links rule, the length check on the server, staff reading a report, and the export of messages from the server. The email notice is not affected, because it carries no words.

## 6. The hard choice: end-to-end encryption and reports

Legal item, owner decision, not reviewed by a lawyer. This section sets out the options side by side and recommends none of them. It is not legal advice; counsel is Omer Hanegbi or Omri Siri, and the owner decides (owner desk, 2026-12-08).

The tension in one paragraph: with end-to-end encryption only the two members' browsers hold the keys, so the site, its staff and anyone who reaches the database or a backup read nothing. The same fact means staff can no longer read a reported message unless the member who reports it hands the words over, and cannot check that the words handed over are what was really sent unless extra cryptography (message franking, section 2) is built. The site admits members from 16 (owner decision, 2026-12-08), keeps adults and minors apart in the day chat, and has safety duties toward the people who use it; what those duties require is the legal question.

How Signal handles it: Signal reads no words. "Report spam and block" sends Signal only the sender's phone number and a one-time anonymous message number, and Signal acts on that and on sending behaviour (S18, ESTIMATED, two sources). WhatsApp, also end-to-end encrypted, takes the other road: a report sends the reported message and the ones just before it in readable form (S27, ESTIMATED). Message franking is the published way to prove that a reported message is genuine (S28).

| Option | What it protects | What it gives up | Build size |
|---|---|---|---|
| A. Today: plain text on the server | Staff can read any reported message in full and act on it; a court order or a safety question can be answered from the database | Everyone with database, console or backup access can read every message; a database leak exposes every conversation; members are not told this today (section 1.7) | None |
| B. Plain text, kept a short time, told honestly | Same report handling as A while a message exists; less is exposed in a leak because old messages are deleted; members know the facts | The server and its operators can still read everything inside the keeping time; reports about old messages cannot be checked; backups keep a deleted message up to about 97 days unless backup rules change too | Small (slices CH1, CH2), no schema change |
| C. End-to-end encrypted, the reporter sends the words | Staff, operators, a leak and a backup read nothing that nobody reported; staff read what the reporter chose to send | Staff cannot prove the sent words are genuine (a reporter can invent text); no review of a member's other messages; site-side checks on the words (link rule, length on the server, the export of sent words from the server) move into the browser; a lost browser loses the history (section 5) | Large (CH9 and follow-ups), schema change |
| D. End-to-end encrypted with message franking | As C, and a report can be proved to carry the words really sent, without revealing messages nobody reported | As C, plus more cryptography to build and maintain; the published schemes have needed fixes (Dodis and others, 2018); no ready library was found for a plain-JavaScript site | Largest, schema change |
| E. End-to-end encrypted between adults only; minors' messages stay plain text (or minors get no member messages) | Adults get C or D; staff can read reports about minors in full | Needs the birth date first (the age slice); two kinds of message to explain and maintain; a member turning 18 changes mode | Large, waits for the age slice, schema change |
| F. Signal's own line: no content in a report at all | The most privacy: staff never read words; a report only tells staff who sent unwanted messages | Staff can only act on the pattern (many reports, many blocks), never on what was written | Large (as C), schema change |

Questions the owner answers (owner desk entry of 2026-12-08), each a decision of its own:
1. Which of A to F, or another mix.
2. If messages are kept a limited time (B, or a disappearing timer): the number of days.
3. Whether members under 18 may send or receive member messages at all, and on what terms.
4. Whether a report may carry the reported message alone or also the messages just before it, and how many.

## 6b. Decision of 2026-12-09 and the option it selects (BV-CHAT2)

Owner decisions of 2026-12-09 (Form 21; not reviewed by a lawyer; counsel is Omer Hanegbi or Omri Siri): 623 "model after signal chat. very private and not saved"; 624 "follow the signal model"; 625 "follow the signal model" (under 18, unclear: still OPEN, 6b.4); 626 "No words (Signal way)": a report carries no words, only the sender's id and a one-time message number. Owner correction: Signal is the privacy model for every site; Facebook and LinkedIn only for the social parts of Better Volunteer. This section is a proposal for the owner to confirm; it is not legal advice.

### 6b.1 The option: F, built on C
- Chosen: F (no words in a report) on top of C (end-to-end encrypted, the reporter's device holds the words). Why: 623 says "very private and not saved" and 626 says no words, which is Signal's line (S18). D (franking) exists to prove reported words are genuine; with no words in a report it has nothing to prove, so it is dropped (not built, and no unfinished cryptography to maintain). A and B are plain text on the server, which 623 rules out. E (minors stay plain text) would let staff read minors' messages and cut against "no words" and the owner's correction, so it is not proposed; minors are handled by the rule in 6b.4.
- What F costs, in the owner's own terms: staff can never read what was written. They act on who was reported by how many different members (section 6b.5). This is what Signal does (S18, ESTIMATED).
- Plain statement of the gap: today's staff reading of a reported message (section 1.5) ends for member messages when encryption ships.

### 6b.2 What the server holds (proposal; numbers are the owner's)
| Item | Held | For how long |
|---|---|---|
| A message, locked in the sender's browser | Only the locked bytes, addressed to the recipient's device, until that device fetches it | Deleted at delivery. If never fetched: deleted after an expiry the owner names (proposal 14 days; Signal's own period was not read, so this is not claimed as Signal's) |
| Public keys of each member's browser | Yes (needed to lock messages for them) | While the device is linked |
| Who wrote to whom, and when it was sent | Yes while the message waits (the server must route it). Sealed sender (S6) is not proposed | Removed with the message |
| A one-time message number with the sender's id, for reports | Yes, a short ledger of random numbers (no words, no recipient text) | Proposal: 30 days, then deleted. Without it a report with no words cannot name a sender. Owner decision |
| Blocks, request state (Accept, Delete, Block), send counts | Yes, as today, because the server enforces them | As today |
| Words, drafts on the server, read marks | No. Drafts and history live in the member's browser | Not applicable |
| Backups of the database | Hold the same few rows above, never words | Today's 90 days plus 7 (`docs/OPS.md`), so "not saved" is true for words, not for the routing rows |
Not claimed: that the site keeps no metadata. It keeps who wrote to whom while a message waits and the report ledger. Signal's published position is similar in spirit and smaller (S4: created and last connected only; ESTIMATED for message routing, S5).

### 6b.3 What a website cannot honestly promise, and a lost browser
- Cannot promise "not even we can read it": the server sends the program on every visit (W1); a forced or taken-over server could send changed code to one member. The texts say "locked on your device, we do not keep your messages", never more.
- Cannot promise history on a lost device. History is in the browser only (W3, W4). A cleared browser, a new phone, or Safari's 7 days without a visit (unless the site is on the Home Screen) loses it. Mitigations, each a slice: a recovery key shown once, like Signal's backup key that Signal never sees (S26), and linking a second browser by a code, like Signal's linked devices (S24). Without them a member starts again with an empty chat; messages that were delivered to the lost browser are gone for good, since the server deleted them.
- Several browsers: each holds its own key and each message is locked once per browser. Until linking exists only one browser at a time.
- Existing plain messages: today's messages are plain text and cannot be locked afterwards. The owner decides (desk question): offer a download, then delete them from the server (proposal), or leave them. Backups keep a deleted row up to about 97 days.
- Messages to an unclaimed nonprofit (QueuedMessage) cannot be locked for a nonprofit that has no key: proposal, the sender is told to try again after it is claimed, and nothing is queued. The day chat (SO2) and business messages (TL1) stay OFF; each needs its own design (a group key for a day chat). Nothing here switches them on.
- Site checks on the words (link rule, length) cannot run on the server; the sender's browser applies them, and the server only caps counts and byte size.

### 6b.4 Members under 18 (OPEN owner decision, 625)
Signal's practice (S10; the support page was seen in search results only, the Wikipedia-weak and parenting pages are secondary, so ESTIMATED): one minimum age (13, higher where a country's law asks), no age check, no parental tools, no separate message rule for teens; protection is the message request, block and report. The site's own minimum is 16 and a birth date is coming (L2). Options for 16 and 17 year olds, none chosen:
1. Signal exactly: the same as adults, with the request step. Least data; no adult-to-minor limit.
2. Signal plus one limit (proposal): the same as adults, and an adult who is not already a connection or a fellow member of a day cannot start a conversation with a minor; a minor can always accept, delete or block. Needs the birth date.
3. No member messages for under 18 until the owner opens it.
Whatever is chosen, a report with no words means staff cannot read what an adult wrote to a minor. Whether that is acceptable, and what a duty of care requires, is for counsel (Omer Hanegbi or Omri Siri) and goes to the owner desk. This design gives no legal advice.

### 6b.5 What staff see and do with a report that has no words
The report screen sends the sender's id and the one-time number only (S18). Staff see a list of senders with the number of different members who reported them in a window. Proposal for the owner: from 3 different reporters in 30 days a sender lands on a review list; staff may "hide this member's sending" (exists today as `SendingLine`) and nothing else. The numbers are DRAFT. One member reporting again and again counts once. The risk is false reports by a group; that is the cost of not reading words, and it is stated, not hidden.

## 7. Build plan in slices (rewritten 2026-12-09; each is also in `docs/PLAN.md`, section "BV-CHAT")

The data move between the two databases (CS3) ran (#329), so schema slices are no longer held by it. Slices that tell members about their data wait for the owner's wording (item 627). Order, with what waits on what:

| Order | Slice | What | Schema | Waits for | Model, effort | Done when |
|---|---|---|---|---|---|---|
| 1 | CH3 | Conversation screen: `/messages/with/<member>/`, both directions oldest to newest, reply box at the bottom, logical properties; the page reads messages through one function so a later slice can swap the source | No | Nothing | Sonnet, medium | Both directions show, a reply sends, block rules hold, screenshots at 375 and 1280 px in English and Hebrew |
| 2 | CH4 | New messages without a reload (self-hosted htmx polling) | No | CH3 | Sonnet, medium | A message sent in one browser appears in the other within the polling time, no inline script, CSP unchanged. Note: under encryption the browser, not the server, draws the words, so the polling part is replaced by CH11; the layout, the block rules and the screens stay |
| 3 | CH9 | Encryption study: working proof in a branch, never merged (browser key, recovery key, two browsers, CSP change for libsignal or Web Crypto, Safari and Chrome, 375 px) | No | Owner confirms option F on C (item 623) | Opus, high | Written result with measured numbers and the list of what stops working |
| 4 | CH5 | Message requests: first message from a member you never wrote to waits under Requests with Accept, Delete and Block; the sender sees nothing until accepted | Yes | CH3 | Sonnet, medium | A stranger's message never reaches the Inbox before Accept; the four paths are tested |
| 5 | CH10 | Report with no words: sender id and one-time number only, the ledger and its purge, the staff list of 6b.5; plain-text report reading stays until CH11 ships | Yes | CH5, item 626 confirmed | Sonnet, high | A report stores no words, staff see counts by sender, the ledger is purged on time, tests for repeat reporters |
| 6 | CH11 | Locked messages: key in the browser, locking in the sender's browser, the server mailbox that holds only undelivered bytes with expiry, no words stored | Yes | CH9 result and the owner's go, CH5, CH10 | Opus, high | A message crosses two browsers, the server row holds no readable words and is gone after delivery, expiry job tested, security review passed |
| 7 | CH12 | Recovery key and second browser by code; the empty-history screen after a loss | Yes | CH11 | Opus, high | Restore on a fresh browser proven; a lost key shows the plain message |
| 8 | CH2 | Retire the plain path: owner's choice for old messages (download then delete), purge job, backups note, QueuedMessage closed | Yes | CH11, owner's choice on old messages | Sonnet, high | No plain member message rows remain; tests; the OPS backup note updated |
| 9 | CH6 | Disappearing timer per conversation, kept on the devices; default for new chats; the screenshot line | Yes | CH11, owner's days (624) | Sonnet, medium | Both browsers delete at the time; ships OFF |
| 10 | CH7 | Delivered and read marks with one two-way switch | Yes | CH11 | Sonnet, medium | Read shows only when both have the switch on |
| 11 | CH8 | Age rule (6b.4) | Depends on the age slice | Birth-date slice, item 625, counsel's answer | Sonnet, high | The chosen rule holds in request, send and reply, tested with an adult and a 16 year old |
| 12 | CH1 | Honest wording on the Privacy page and beside the report button, using 6b.2 and 6b.3 | No | Item 627, all of the above | Sonnet, medium | The words match the measured facts, a test pins them, shown at 375 px |

CH3 and CH4 stay first because they change no data and help whichever way the owner decides. Opening the chat to members (a switch) waits for CH11, CH12, CH8 and CH1 together.

## 8. Note for the other projects

For any of the owner's sites that gains a chat (the owner's words of 2026-12-08: "in any of the sites when a chat exists"):

1. Start with the least stored: no words in logs, no sender or words in email notices, a set keeping time, and backups that follow it.
2. Tell people, on the privacy page and next to the report button, what is kept, for how long and who can read it. Never promise "not even we can read it" from a website (section 5).
3. Copy Signal's shape for strangers: a message request with Accept, Delete and Block, and a silent block.
4. Decide how reports work before building encryption: staff reading the words and full end-to-end encryption cannot both hold (section 6). It is the owner's decision, marked as a legal item, never answered by Claude.
5. Signal is the privacy model for every site (owner, 2026-12-09); Facebook and LinkedIn are models only for Better Volunteer's social parts.
5b. If the site admits minors, set the age rule for private messages before the chat opens.
6. A conversation screen (one thread per person, reply at the bottom) is what makes it feel like Signal; it needs no encryption.

## 9. Sources

All read on 2026-12-08 by two research passes. Pages marked (Signal) count together as one source.

1. (Signal) https://signal.org/docs/
2. (Signal) https://signal.org/blog/pqxdh/
3. (Signal) https://signal.org/blog/spqr/
4. https://blog.quarkslab.com/triple-threat-signals-ratchet-goes-post-quantum.html
5. https://www.schneier.com/blog/archives/2025/10/signals-post-quantum-cryptographic-implementation.html
6. https://eprint.iacr.org/2025/078
7. EFF Surveillance Self-Defense: https://ssd.eff.org/module/how-to-use-signal
8. (Signal) https://signal.org/bigbrother/
9. ACLU: https://www.aclu.org/press-releases/government-rescinds-gag-secret-surveillance-order-after-aclu-intervenes
10. Malwarebytes: https://www.malwarebytes.com/blog/news/2021/04/signal-app-insists-its-so-private-it-cant-provide-subpoenaed-call-data
11. (Signal) https://signal.org/docs/specifications/sesame/
12. (Signal) https://signal.org/blog/sealed-sender/
13. Martiny and others, NDSS 2021: https://ndss-symposium.org/ndss-paper/improving-signals-sealed-sender
14. (Signal) https://signal.org/blog/private-contact-discovery/
15. (Signal) https://signal.org/blog/signal-private-group-system/
16. Chase, Perrin and Zaverucha (abstract read): https://eprint.iacr.org/2019/1416
17. (Signal) https://signal.org/blog/phone-number-privacy-usernames/
18. TechCrunch: https://techcrunch.com/2024/02/20/signal-now-lets-you-keep-your-phone-number-private-with-the-launch-of-usernames/
19. Lawfare: https://www.lawfaremedia.org/article/at-signal-a-revolution-in-messaging
20. (Signal) https://signal.org/legal/
21. Freedom of the Press Foundation: https://freedom.press/training/locking-down-signal/
22. (Signal) https://signal.org/blog/disappearing-messages/
23. Wikipedia (weak): https://en.wikipedia.org/wiki/Signal_(messaging_app)
24. (Signal) https://signal.org/blog/message-requests
25. Android Police: https://www.androidpolice.com/signal-is-taking-the-fight-to-spammers-with-new-message-requests/
26. Engadget: https://www.engadget.com/signal-app-messaging-controls-161426849.html
27. (Signal) https://signal.org/blog/keeping-spam-off-signal/
28. SecurityWeek: https://www.securityweek.com/signal-working-improving-anti-spam-capabilities/
29. How-To Geek: https://www.howtogeek.com/708684/how-to-turn-off-typing-indicators-in-signal-or-turn-them-on/
30. OSXDaily: https://osxdaily.com/2021/02/28/disable-read-receipts-signal/
31. Digital Trends: https://www.digitaltrends.com/phones/signal-messenger-tips-and-tricks/
32. Pocket-lint: https://www.pocket-lint.com/phones/news/152330-what-is-signal-how-do-you-use-it-features-explained-tips-and-tricks/
33. (Signal) https://github.com/signalapp/Signal-Desktop/issues/4466
34. BleepingComputer: https://www.bleepingcomputer.com/news/security/signal-downplays-encryption-key-flaw-fixes-it-after-x-drama/
35. 9to5Mac: https://9to5mac.com/2024/07/12/signal-encryption-key-vulnerability/
36. (Signal) https://github.com/signalapp/Signal-Desktop/pull/6849 (counted with 34 and 35 as the third, Signal's own, source)
37. (Signal) https://signal.org/blog/a-synchronized-start-for-linked-devices/
38. heise: https://heise.de/-10259578
39. (Signal) https://signal.org/blog/signal-pins/
40. Matthew Green: https://blog.cryptographyengineering.com/2020/07/10/a-few-thoughts-about-signals-secure-value-recovery/
41. (Signal) https://signal.org/blog/introducing-secure-backups/
42. TechCrunch: https://techcrunch.com/2025/09/08/signal-introduces-free-and-paid-backup-plans-for-your-chats
43. Help Net Security: https://www.helpnetsecurity.com/2025/09/09/signal-secure-backup-feature/
44. ProPublica: https://www.propublica.org/article/how-facebook-undermines-privacy-protections-for-its-2-billion-whatsapp-users
45. Gizmodo: https://www.gizmodo.com/whatsapp-moderators-can-read-your-messages-1847629241
46. Facebook Messenger Secret Conversations whitepaper (outline read): https://about.fb.com/wp-content/uploads/2016/07/messenger-secret-conversations-technical-whitepaper.pdf
47. Grubbs, Lu and Ristenpart, CRYPTO 2017: https://eprint.iacr.org/2017/664
48. Dodis, Grubbs, Ristenpart and Woodage, CRYPTO 2018: https://eprint.iacr.org/2019/016
49. Cloudflare: https://blog.cloudflare.com/cloudflare-verifies-code-whatsapp-web-serves-users/
50. Meta Engineering: https://engineering.fb.com/2022/03/10/security/code-verify/
51. InfoQ: https://www.infoq.com/news/2022/03/code-verify-browser-extension/
52. Mozilla Hacks: https://hacks.mozilla.org/2026/05/trustworthy-javascript-for-the-open-web/
53. MDN: https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/generateKey
54. W3C Web Cryptography API: https://www.w3.org/TR/WebCryptoAPI/
55. InfoQ: https://infoq.com/articles/dpop-key-storage-unsolved-problem
56. WebKit: https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/
57. The Register: https://www.theregister.com/2020/03/26/apple_relax_were_not_totally/
58. iTnews: https://www.itnews.com.au/news/apple-cops-flak-for-deleting-local-browser-storage-after-7-days-539833
59. Matrix Rust SDK: https://matrix-org.github.io/matrix-rust-sdk/matrix_sdk/encryption/recovery/struct.Recovery.html
60. Element: https://github.com/element-hq/element-web/issues/15416

Added 2026-12-09 (search summaries only, the pages were not opened, so no row was upgraded): Signal's age line also appears at https://support.signal.org/hc/en-us/articles/360007059412, https://www.internetmatters.org/advice/apps-and-platforms/social-media/signal/ and https://www.esafety.gov.au/key-topics/esafety-guide/signal; the report's two data items at https://www.securityweek.com/signal-working-improving-anti-spam-capabilities/ . Signal's expiry period for an undelivered message was not found: it is not claimed.

To strengthen the ESTIMATED rows: read Signal's help pages (support.signal.org) by another route, WhatsApp's report help page, and a third independent page for S5, S11, S15 to S18.
