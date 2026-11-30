# Identity notes (ID1)

## State
- Built OFF. Setting `BV_IDENTITY_PROVIDER=didit` plus `BV_DIDIT_API_KEY`, `BV_DIDIT_WORKFLOW_ID` and `BV_DIDIT_WEBHOOK_SECRET` (Secret Manager, never the repository) turns the provider part on. A missing value keeps everything off.
- Not verified: the provider's endpoints (`POST /v2/session/`, `DELETE /v2/session/<id>/delete/`), the status words and the webhook signature were written from the provider's public documents and an assumed scheme (HMAC-SHA256 of `<timestamp>.<body>`, headers `X-Timestamp` and `X-Signature`). Confirm each in the provider's sandbox before any switch-on (item 510). Only `signing.py` and `client.py` change if they differ.
- No screen-reader check (VoiceOver, TalkBack) of the two pages has been made.

## For the next slice
- No other slice asks for a check yet. A slice that needs one calls `rules.needed(user, moment)` (true only when the provider is on, the moment's flag in `data/identity.json` is true, and the member has no verified check) and sends the member to `identity:index`. Turn the moment's flag on only with its slice.
- Minors: `quests.minors.is_minor` is called through the module; today it is always false.
- A deleted account deletes its outcomes (foreign key cascade; item 515).
- The index page overrides the content security policy for its own response so the redirect to the provider's host is allowed (`views.start_csp`); no other page changes.
