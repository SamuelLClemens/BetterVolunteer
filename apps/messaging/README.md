# messaging: messages between members with a silent block (M2, OFF)

Switch: `enabled` in `data/messaging.json` (DRAFT, false): every page is a 404 and every send refuses until a pull request flips it. Also `messages_per_day` (20), `max_length` (2000) and the report `reasons`.

- Pages (`docs/SITEMAP.md`): `/u/<handle>/message/` write, `/messages/` inbox, `/messages/sent/`, `/messages/<id>/` (Report, Block), `/messages/blocked/` (Unblock). Signed in with a verified address only; `noindex`.
- Rules live in `services.py`: `send` (cap, silent block, drafts), `queue_for_nonprofit`, `report`, `block_sender`, `unblock`. Views only call them.
- Silent block: a blocked sender's message is stored with `delivered=False`, shown in their Sent list like any other, never in the recipient's inbox; same replies and the same cap count.
- Market (M1): the recipient's known country must equal the visitor's market; lists show only that market; direct links to the other market 404 (nothing is deleted).
- Notes: `NOTES.md`.

## Change recipes
- Limits or the switch: `data/messaging.json`. Report reasons: the same file.
- Release the queue for a claimed nonprofit: a later slice reads `QueuedMessage` by `country` and `identifier`.
