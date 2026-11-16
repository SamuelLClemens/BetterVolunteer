# apps/volunteers

A nonprofit's volunteer list, what keeps people coming, and the waiting list of a full day (slice NP2). Earlier slices' notes for the next one: `NOTES.md`.

- **Volunteer list** (`/o/<org>/manage/volunteers/`, nav item Volunteers): everyone who signed up for the nonprofit's days or has verified hours, with days signed up for, came to and not come to, a share once 3 past days exist, skills, tags; filters, CSV, one page per person (`views.py`, `services.py`, `stats.py`, `csvfile.py`). Team only; counted from the nonprofit's own days only.
- **Tags and private note** (`models.VolunteerNote`): tags always, the note behind `notes_enabled` in `data/volunteers.json` (OFF, legal item 129).
- **Waiting list of a full day without roles** (`waiting.py`, `models.DayWaiter`): `wait`, `unwait`, `fill`; `apps/events/services.py` calls `fill` when someone leaves or places are added.
- **Confirmation two days before** (`confirm.py`, run by `manage.py remind_days`) and the one-tap "I cannot come" page (`tokens.py`, `waitviews.py`); notice kinds in `kinds.py`.
- **Widget and badge** (`embed.py`, `embedviews.py`, `templates/volunteers/embed/`): framable cards for the nonprofit's own site, and the team's codes and share links (`snippet.html`); switch `embed_enabled` (OFF, legal item 135).
- **Demand insight** (`demand.py`, `demandviews.py`): counts of members near the nonprofit who follow its causes or hold the skills its roles need, never under the floor; switch `demand_enabled` (OFF, legal item 136).
- Numbers and the switch: `data/volunteers.json` (DRAFT), read through `config.py`.

Rules live in `services.py`, `waiting.py` and `stats.py`; tests in `tests/` cover anonymous, another organisation and the owner, and the other country's addresses.
