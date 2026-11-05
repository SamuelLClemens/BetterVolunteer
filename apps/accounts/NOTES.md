# apps/accounts notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- C1 (accounts)

## Carried
- Carried from C1: ru, fr, pt-br and de lose the brand name beside "Join" on phones; admin-made users needed a second code (fixed in the code-page trap pull request: the first correct sign-in code now verifies the address); German du/Sie (T2); rate limits per instance. Code-page trap (fixed 2026-10-24, `fix/code-page-trap`; `apps/accounts/stages.py`, `pending.py`): Log in and Join never redirect to a code page (a same-door entry under 180 s stays with a note, an older or other-door one is cleared), Cancel is our own POST `/accounts/code/cancel/`, each code page posts only to its own URL (tested); allauth's limits stay (3 codes a minute per address, 20 per IP); the note's nine translations are machine drafts (T2). Sign-in link, passkeys and authenticator app (`feat/auth-link-passkey-totp`, owner's choices 2026-10-29: optional for everyone, app is a second step after the link, recovery codes then a staff reset in the admin): why Join sent an existing user to a code page for a code that was never made, and what replaced it, are in `apps/accounts/README.md`; the owner's real-site proof (link, passkey on the phone, app) is the open step; Log in and Join strings changed, so their he text is English until T1.
