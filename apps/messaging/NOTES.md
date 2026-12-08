# apps/messaging notes: what earlier slices left for the next one

## M2 (this slice, additive `messaging/0001`)
- Built: member to member messages, inbox, sent, report, silent block, daily cap, drafts, queue model for unclaimed nonprofits, data export, read-only admin (reports with the reported text; the queue).
- Not built: message notices by email; staff action on a report (hide a member's sending); the Sent list does not show a message held for an unclaimed nonprofit; a scheduled run of `invite_nonprofits` (the invitation is also tried right after each queued message, so the command only retries what the day's ceiling held back; the go-live session may add it to `daily-jobs`).
- Drafts (`Draft`, one per member and target) are written whenever a send is refused or the daily cap is hit, and by Save as draft; a successful send removes that draft. Nothing is deleted by a block, a report or a market switch.
- Message text is never logged. A deleted sender's link is cleared; the recipient keeps the text.
- Recipients with an empty `User.country` (accounts made before L9) can be written to in either market.

## Follow-ups (branch `feat/messaging-followups`, additive `messaging/0002`)
- Built: "Message this nonprofit" on unclaimed (`orgs/listed.html`) and claimed approved (`orgs/page.html`) nonprofit pages, via the tags in `templatetags/messaging_tags.py`; "Send a message" on a public profile; an Inbox item with the unread count in the account menu (`context.py`, drawn only while on and verified); release of the queue on approval; the invitation email (`queue.py`, `invite_nonprofits`).
- Release goes to the nonprofit's owners and admins as ordinary messages (`Message.org_name` says it was written to the nonprofit). The silent block applies per team member; a team member who is the sender gets no copy. Each `QueuedMessage` is released once.
- Invitation: only to a public contact address the nonprofit's own site published (`Enrichment.email`, not hidden, valid); the email holds the count and the claim link, never the sender, the text or the address; one per register entry, kept by `NonprofitInvite` (made before the send, removed when the send is refused or the day's notice ceiling is reached, so a later run retries). Public lists (schools, libraries, authorities) are not writable.
- Switch: `enabled` in `data/messaging.json` was set true in this pull request on the owner's word of 2026-11-11.

## SU1
- Carried from SU1 (`outreach.py`, `demand.py`, `queue.deliver`, `invite_supply`; additive `messaging/0003`; switch `enabled` in `data/supply.json`, OFF): see `apps/orgs/NOTES.md` "SU1". `queue.invite` now also keys on the address (`address_used`) and `NonprofitInvite.kind` says "messages" or "outreach".

## MS1 (messaging safety before invitations widen; additive `messaging/0004`)
- Staff queue of message reports at `/messages/staff/` (SITEMAP row MS1): open reports, oldest first, each with its reason, the reported words (cut to 300 characters), the sender and the reporter. Staff with `messaging.change_messagereport` and `is_staff` only; a visitor is sent to log in, anyone else gets 403; never cached, `noindex`.
- "Hide this member's sending" (POST) holds every message the sender sent, from every recipient (`delivered` false; the rows stay), settles every open report about them as "hidden" and tells nobody. "Reviewed, no action" settles one report. "Show sending again" (POST) lets new messages through; held ones stay held, as after a block.
- Rules in `hiding.py`: `hide`, `show`, `hide_for_report`, `settle`, `open_reports`, `is_hidden`, `hidden_ids`, `hidden_members`. The add-only lines are `SendingLine`; the newest line of a member decides. Staff views in `staff.py`.
- A new message from a hidden member, or one a block holds, is saved with `delivered` false: the recipient never sees it, the sender's Sent list shows it like any other, and it makes no notice and no email.
- A hidden member's messages to an unclaimed or claimed nonprofit wait: `queue.release` skips them and `queue.invite` does not count them. When the sending is shown again, the next release delivers them.
- Email notice: `apps/notify/messagekinds.py` registers the kind `message_received` (email on; the member's choice on the preferences page applies). `notices.tell_new_message` keys the notice by the UTC day, so the unique key of `notify.services.send` allows one notice a member a day, and the email goes through the day's ceiling (`apps/notify/mail.py`). The notice and its email name no sender and carry no words. A notice also appears in the member's list of notices, so the account menu shows a Notices count beside the Inbox count.
- Tests: `tests/test_ms1_hiding.py`, `tests/test_ms1_notice.py`, `tests/test_ms1_queue.py`. Existing tests that list every email-capable kind now include `message_received`; the Inbox unread test checks the Inbox item itself.
- Not built, decisions for the owner: whether a member whose sending is hidden is ever told (today: no, as for a block); whether held messages come back when sending is shown again (today: no, as after a block); a staff note on a hide (none is kept beyond the reason).

## CH3 (2026-12-09)
- Conversation page `/messages/with/<handle>/` (`views_thread.py`, `conversation.html`): reads only through `services.thread` (newest 100, oldest first) so CH11 can swap the source; sends through `services.send`. No schema change, no script, no outside call. Their words show only when `delivered`; when you blocked them the reply box is gone and a POST is a 404. The page needs the handle's profile to pass `recipient_for` (same rule as writing). CH4 adds polling on top.
