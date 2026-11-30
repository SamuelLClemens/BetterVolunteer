# Response accountability (N1): notes

## Built
- `Intake` (org, event, user, kind signup or role_request, created_at, response, responded_at, responded_by, nudged_at). Additive migration only.
- A sign-up joins at once, so "response" for it means: the team pressed Seen, or sent a message to the day. A role request is answered by approve or decline (`events.roles.decide`). Withdrawn requests are left out of the median.
- Median over answered, non-withdrawn rows in the last `window_days` (90). Team view from 3 answers; public line from 10 (floor clamped in `config.py`).
- The public line rounds UP to a bucket (24, 48, 72, 168 hours); beyond that it reads "more than 7 days". Only for an approved nonprofit.
- Export: the `response_times` exporter lists a member's own request times.

## Hooks into other apps (small)
- `events/roles.py` `decide` and `events/messaging.py` `send` call `responses` through a late import.
- `events/management/commands/remind_days.py` also runs `nudge.send()`.
- `orgs/page.html` carries `{% reply_badge org %}`; `volunteers/list.html` links the inbox.

## Not verified
- No screenshot of the inbox at 375 px; no run against PostgreSQL (CI does that).
- Legal item 601 is open; the badge stays OFF until the owner and counsel answer.

## Follow-ups
- Job openings link out and store nothing, so they are not counted.
- A per-day breakdown in the inbox and a CSV of the team's own times.
