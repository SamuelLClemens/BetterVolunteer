Purpose: response accountability for nonprofit teams (slice N1).

- Inbox at `/o/<org>/manage/inbox/` (`responses:inbox`): new sign-ups and role requests nobody has answered.
- Nudge: after `nudge_after_days` (3) without an answer, owners, admins and coordinators get one notice a day per organisation (`nudge.py`, run by `manage.py remind_days`).
- Counter: the median time to a first answer, from stored timestamps (`services.measure`); the team sees it from 3 answers.
- Public line "Usually replies within": `{% reply_badge org %}`, OFF (`badge_enabled`), needs 10 answers; legal item 601.
- Switches and numbers: `data/responses.json` (DRAFT) through `config.py`.
- One `Intake` row per request, written by signals on `SignUp` and `RoleEntry`; answers come from `roles.decide`, a day message, or the Seen button.
- Rules (who may answer, what counts as a response): `services.py`. Tests: `tests/test_n1.py`.
- Notes for the next slice: `NOTES.md`.
