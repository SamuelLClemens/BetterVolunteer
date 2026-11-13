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
