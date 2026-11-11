# apps/messaging notes: what earlier slices left for the next one

## M2 (this slice, additive `messaging/0001`)
- Built: member to member messages, inbox, sent, report, silent block, daily cap, drafts, queue model for unclaimed nonprofits, data export, read-only admin (reports with the reported text; the queue).
- Not built (follow-ups): a "Message this nonprofit" button on nonprofit pages (apps/orgs and its templates belonged to another slice; call `services.queue_for_nonprofit(user, country, identifier, name, body, market)`); a "Send a message" link on public profiles and an Inbox item with `services.unread_count` in the member menu; the invitation email to a nonprofit's public contact and releasing `QueuedMessage` once it is claimed; message notices by email; staff action on a report (hide a member's sending).
- Drafts (`Draft`, one per member and target) are written whenever a send is refused or the daily cap is hit, and by Save as draft; a successful send removes that draft. Nothing is deleted by a block, a report or a market switch.
- Message text is never logged. A deleted sender's link is cleared; the recipient keeps the text.
- Recipients with an empty `User.country` (accounts made before L9) can be written to in either market.
