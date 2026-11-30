# apps/safety notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- E3a (report and hide for profiles and images: `apps/safety`, additive `safety/0001`, four new tables; PR 73, merged 2026-11-04 03:21 UTC, c2aa2df)

## Carried
- Carried from E3a (`apps/safety`, README; `data/safety.json` DRAFT: 10 report sends per member per UTC day, notes of 300 characters, 7 reasons and 3 reasons for showing again; legal item 37; additive `safety/0001`: `Report`, `Resolution`, `HideLine`, `ReportDay`): a member reports a profile at `/u/<handle>/report/` (a form on the public profile; the form page is the same for every handle) and every send ends on `/report/thanks/` whether or not anything was recorded; the limit counts every send, so nothing can be probed. Staff hide and show in the admin (Reports: open ones with item, reason, count, reporter, a Hide action and Reviewed, no action; Hide lines: the add-only history and a form by handle or image number); an item's newest `HideLine` is its state and nothing is deleted. A hidden profile is a 404 to everyone but its owner, staff too (`profiles.can_view`); a hidden image is the owner's alone, checked in `media.visibility.allowed` before any rule; the owner reads the reason on `/profile/` (`{% hidden_notice user %}`, `hide.for_owner`) and in the app (E4 kinds `item_hidden`, `item_shown`, no email); the site has no contact path, so the page says a reply is not built yet. A deleted account's reports and hides stay with the item link and notes cleared; the export has `safety`. E1b is built (Carried from E1b). `/people/` still shows a hidden member's name and level (legal item 37g). Strings stay English outside T1.

## See also
- `apps/profiles/NOTES.md`: E1b (photo and banner) and `profiles.can_view` (a hidden profile).
- `apps/media/NOTES.md`: E1 (`media.visibility`).

## E3b: posting limit, block from a profile, queue counts (2026-11-30)
- Posting limit: `restrictions.set_limit(member, restricted, reason, by, note)` adds a `RestrictionLine` (add-only; the newest line is the state; a repeat of the state adds nothing; staff cannot limit themselves). Staff use Posting limits in the admin (`limitadmin.py`, member by account email). `is_limited` is true only while `restrictions_enabled` in `data/safety.json` is true (OFF, legal items 530 to 534). Where it bites: `memories.services.create` and `ratings.services.save_review` refuse with `restrictions.refusal()`; `messaging.services.send` sets `delivered` False (the sender sees no difference). Journal edits and replies are not covered.
- Block from a profile: POST `/u/<handle>/block/` (`messaging:block_profile`, button "Block this member" in the messaging section of a public profile) uses `messaging.services.block_member`, which applies the sending rule (`recipient_for`), so a handle you cannot open is a 404. It creates the same `Block` row as blocking from a message.
- Queue counts: `uv run python manage.py safety_queue` prints open reports by kind (`queue.open_counts`); review reports have no settle step so all are counted.
- Not built: a shared queue page, a limit that ends by itself, an appeal path, posting limits for entry edits, replies and crew or event text.
