# messaging: messages between members with a silent block (M2, OFF)

Switch: `enabled` in `data/messaging.json` (DRAFT, false): every page is a 404 and every send refuses until a pull request flips it. Also `messages_per_day` (20), `max_length` (2000) and the report `reasons`.

- Pages (`docs/SITEMAP.md`): `/u/<handle>/message/` write, `/nonprofits/<country>/<number>/message/` write to a nonprofit, `/messages/` inbox, `/messages/sent/`, `/messages/with/<handle>/` (CH3 conversation: thread plus reply box, `views_thread.py`, read through `services.thread`), `/messages/<id>/` (Report, Block, link to the conversation), `/messages/blocked/` (Unblock). Signed in with a verified address only; `noindex`.
- Rules live in `services.py`: `send` (cap, silent block, drafts), `queue_for_nonprofit`, `report`, `block_sender`, `unblock`. Views only call them.
- Silent block: a blocked sender's message is stored with `delivered=False`, shown in their Sent list like any other, never in the recipient's inbox; same replies and the same cap count.
- Market (M1): the recipient's known country must equal the visitor's market; lists show only that market; direct links to the other market 404 (nothing is deleted).
- Notes: `NOTES.md`.

## Change recipes
- Limits or the switch: `data/messaging.json`. Report reasons: the same file.
- Nonprofits (`queue.py`): `write` queues and, for a claimed and approved nonprofit, releases at once; `release(org)` runs on approval (`orgs.services.approved`) and hands each waiting message to the owners and admins once (`released_at`); `invite` emails the public contact address once per register entry (`NonprofitInvite`, the notify day ceiling); `manage.py invite_nonprofits` retries what the ceiling held back.
- Staff queue of message reports and the email notice of a new message (MS1): `/messages/staff/`, the rules in `hiding.py`, the notice kind in `apps/notify/messagekinds.py`; notes: `NOTES.md`, "MS1".
