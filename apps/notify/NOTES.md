# apps/notify notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- E4 (notices: `apps/notify`, in-app and email per kind, the day's email count; additive `notify/0001`, four new tables; PR 70, merged 2026-11-04 01:58 UTC, f2db3a5; PR 71, 23f70be, set the ceiling to 60 a day; `guards` and `deploy` passed on both)

## Carried
- Carried from E4 (`apps/notify`, README; `data/notify.json` DRAFT: at most 60 notice emails a day (owner, 2026-11-04: Better Volunteer has priority over Mekong), Resend Free allows 100 shared with Mekong, so 40 stay for sign-in emails and Mekong, whose own sending can only be capped in its project; legal item 35; additive `notify/0001`: `Notice`, `EmailOptOut`, `Recipient`, `EmailDay`): `/notices/` (`notify:list`, unread count in the header menu without JavaScript, POSTs `read` and `read_all`) and `/settings/notices/` (email choices, the link every email carries). Kinds register in `kinds.py`, so S2 adds its own with `services.send(user_id, kind, key=, **facts)` and no schema change (`key` makes a notice once); built: hours verified or declined and correction decided (`hours/notices.py`, inside `services.decide`) and noted hours sent on a claim (`selfreport.send_for_claim`); a clean check-in's automatic verification sends none. A notice holds only a public name, a length, a date and an entry number. Email goes out after commit, skipped for a kind the member turned off; over the day's ceiling the notice stays in the app and its email is skipped and counted, never retried (`EmailDay`, staff read it in the admin); sign-in emails never pass through. The account has no language setting, so `Recipient.language` keeps the one of the last sign-in or choices save. Home query budget is now 17 (the unread count). NOT BUILT: web push (needs a new VAPID key secret and a production setting) and the digest (needs a scheduled job from the go-live session). Strings stay English outside T1.

## See also
- `apps/hours/NOTES.md`: G1b and H1 (`selfreport.send_for_claim`, `hours/notices.py`).
- `apps/waitlist/NOTES.md`: L1 (the confirmation email counts in `EmailDay`).

## L8b
- L8b adds two kinds in `daykinds.py`: `day_message` and `day_reminder` (both email-capable, in-app always, a member's choice and the day's ceiling apply as for every kind). Three limit fields were added to `limits.py` with defaults. Callers: `apps/events/messaging.py`, `reminders.py`.
- The digest still needs its own scheduled job; the two daily jobs (`remind_days`, `notify_openings`) are scheduled by `.github/workflows/daily-jobs.yml`, see `docs/OPS.md` "Daily jobs".
