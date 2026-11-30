# Identity check (slice ID1)

A member may prove who they are, or that they are over 18, through a hosted check by the provider (Didit). Only the outcome is kept. The whole slice is OFF while `BV_IDENTITY_PROVIDER` is unset (legal items 19 and 510 to 518).

- A member starts at `/identity/`; `rules.start` makes a pending row and `client.create_session` returns the provider's address, which must begin with the provider's host. The row id is the only value sent.
- The provider calls `/identity/webhook/` (no language prefix). `signing.py` checks an HMAC over the timestamp and body; a bad call is 403. `rules.finish` keeps the outcome, computes over 18 from the reported date and drops the date, then deletes the provider's copy.
- The table has no name, number, image or date-of-birth field (`models.py`; a test names every field).
- An in-person check is made by a nonprofit's owner, admin or coordinator for a volunteer of its days (`rules.record_in_person`); the team member is named. Switch `in_person_enabled` in `data/identity.json`.

## Entry points
- Rules: `rules.py` (`needed`, `is_verified`, `is_over_18`, `start`, `finish`, `record_in_person`). Other slices ask `rules.needed(user, moment)`.
- Provider: `client.py` (network), `signing.py`, `config.py` (switches, secrets from the environment).
- Pages: `views.py`, `urls.py`. Export: `export.py`. Retry: `manage.py delete_provider_sessions`.

## Change recipes
- Moments, host, window → `data/identity.json` (DRAFT). Notes for the next slice: `NOTES.md`.
