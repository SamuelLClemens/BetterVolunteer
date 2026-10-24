# accounts: sign-up, log in, settings, export and delete

- Sign-in (C1): passkey or emailed code, no passwords, built on django-allauth. Our pages: `/login/` (`accounts:login`), `/join/?as=member|nonprofit|business` (`accounts:join`, the door is saved as `User.start`), `/settings/` with `/settings/export/` and `/settings/delete/`. allauth's plumbing (code entry, logout, passkey pages) lives under `/accounts/…`; its own login and sign-up addresses redirect to ours.
- Rules in `services.py`: `may_join` (invitation-only while `INVITE_ONLY` is on; add addresses as `Invitation` in the admin; `BV_INVITE_ONLY=0` opens sign-up), `start_url` (C2 sends organisation owners to their dashboard), `export_data` and `delete_account`. Apps that hold personal data register `@services.exporter("name")` so the export stays complete.
- Deleting an account needs a sign-in from the last `RECENT_SIGN_IN_SECONDS` (300): `signals.py` stamps each session at sign-in (code, passkey or sign-up), `services.signed_in_recently` reads it, and an older session is ended so the person logs in again and returns to the page. `signals.py` also adds a verified EmailAddress on the first correct emailed sign-in code for a user who has none (made in the admin or a script), so one code is enough and no second email-verification code follows. allauth's own re-authentication cannot do this for people with no password and no passkey.
- allauth hooks in `adapter.py`: invite check, no second step after a code when a passkey exists, start pages. 18+ and the door are fields added by `forms.JoinFields`.
- Code pages (join and log in): Log in and Join never redirect to a code page. `stages.py` makes allauth's stages non-resumable (`adapter.get_login_stages`), and `pending.py` decides what a half-finished code entry becomes when either page opens: the same door within `GRACE_SECONDS` stays (the page adds a note linking to its code page), an older or other-door entry is cleared, and sending the form starts again. Cancel posts to `account_cancel_code` (`/accounts/code/cancel/`), which clears the entry and opens Log in; `EmailCodeView` sends a code page with nothing to finish to Log in instead of an error.
- Templates: ours in `templates/accounts/`; allauth's pages wear the site shell through `templates/allauth/` (layout and form elements) and `templates/mfa/webauthn/` (passkey pages, worded as "passkeys"). Email text: `templates/account/email/`.
- Model: `models.py` (`User`, `UserManager`, `Invitation`). No usernames. Admin: `admin.py`. Signals: `signals.py`.
- Tests: `tests/` (join, login, login code, code page and cancel, pending entries, settings, services, user).

## Change recipes
- Invite someone → admin: Invitations → add the email (or `Invitation.objects.create(email=…)`).
- Open sign-up at launch → set `BV_INVITE_ONLY=0` and remove the pilot notes in `templates/accounts/join*.html`.
- Add a profile field → `models.py`, `makemigrations accounts`, then `forms.py` and `settings.html`.
- Where people land after logging in → `services.start_url`; after joining → `services.after_join_url`.
- Email wording → `templates/account/email/*.txt` (the base greeting is `base_message.txt`).
- Production email → `MAILERS` in `config/settings/prod.py` reads `DJANGO_EMAIL_HOST`, `_PORT`, `_USER`, `_PASSWORD` (slice A2 supplies them).
