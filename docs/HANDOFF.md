# Handoff — 2026-10-13

## Shipped
- C1 accounts — `feat/c1-accounts` — [PR #4](https://github.com/SamuelLClemens/BetterVolunteer/pull/4) (commits 54225f9, 36022fc): passkey and emailed-code sign-in (django-allauth, no passwords), `/login/`, `/join/?as=` (door saved as `User.start`), 18+ confirmation, invitation-only (`Invitation` in the admin, `BV_INVITE_ONLY=0` opens), `/settings/` with export and delete, account menu and Log out, `apps/home` at `/home/`; a signed-in `/` opens the start page. Details: `apps/accounts/README.md`.
- B4 prep — `feat/b4-domain`: `docs/GO-LIVE.md` (beginner guide, 8 phases), main address now bettervolunteer.org (decided 2026-10-14; .com redirects), `CUSTOM_HOSTS` repository variable feeds `DJANGO_ALLOWED_HOSTS` in `deploy.yml`, DNS goes to Cloudflare (registrar stays Namecheap).
- GO-LIVE phases 1-2 done (2026-10-16): Google project `bettervolunteer-prod-4817` (number 536378759014; placeholder `bv-web` answers HTTP 200), Neon project in Frankfurt, both addresses in Secret Manager (pooled and direct hosts match), GitHub variables and `DEPLOY_ENABLED=true` set. The first real deploy has NOT run yet: the guards run after PR #5 finished before the switch was set, so deploy was skipped; the next merge to `main` (or Actions, deploy, Run workflow) starts it.
- Fixes found on the first real run: `gcp-bootstrap.sh` set the gcloud quota project before the project existed (USER_PROJECT_DENIED) and did not retry the registry create; `scripts/store-db-secret.sh` stores a Neon address from the clipboard without printing it (a secret pasted at a normal Terminal prompt runs as a command). The old Neon project, whose password was pasted in chat, was deleted.

## Verified
- Reviewed independently (2026-10-13): 80/80 browser checks at 375 and 1280 px (email code, passkey with a virtual device, `next=`, invite-only, 18+, export, delete, CSP). Review fixes: deleting needs a sign-in from the last 5 minutes (`services.signed_in_recently`); the passkey Join page now says an emailed code comes first.
- Chrome over CDP, 375 and 1280 px: sign-up to sign-out 58/58 checks; passkey sign-up 10/10; 10 languages x 8 pages x 2 widths 161/161 (no sideways scroll, name never cut); 0 CSP violations.
- `check.py` green, ruff clean, 114 tests (SQLite), migrations complete, `check --deploy` clean, 0 untranslated (machine translation, T2).
- Not run locally: PostgreSQL (CI does).

## Not done / known issues
- Phones: visitors in ru, fr, pt-br and de lose the brand name beside the long "Join" (the logo still links home).
- Users made in the admin or by `createsuperuser` have no verified email, so their first code login asks for a second code.
- Passkey changes need a login within 5 minutes; someone who lost their only passkey logs in again by code first.
- The Join error reveals whether an address is invited (accepted for the pilot).
- Passkeys belong to the exact host name (allauth uses the request host): passkeys made on the run.app address do not work on bettervolunteer.com. Register no real ones before B4.
- German uses "du" on the public pages (A3) and "Sie" in accounts: choose one register in T2.
- Rate limits live in each instance's memory; production needs a shared cache (A2).
- Intel Macs run `cryptography` 48.0.1 (no newer wheel; advisories fixed in 49+); Linux and Apple silicon get 50.x.

## Open decisions (need the user)
1. Production email: verify bettervolunteer.org in Resend (GO-LIVE phase 7). Code still to write once the account exists: a `bv-email-password` secret, `--set-secrets` and the `DJANGO_EMAIL_*` variables in `deploy.yml`. Without it no member can receive a sign-in code.
2. Legal (Omer Hanegbi or Omri Siri): is a self-confirmed 18+ box enough, and what are the export and deletion retention rules? Record the outcome in `docs/PLAN.md`.
3. Shared rate-limit cache for production. Recommended: a database cache table in A2.

## Next session prompt
> Go-live first: read CLAUDE.md, docs/HANDOFF.md and docs/GO-LIVE.md; continue at the first phase the owner has not finished.
> After go-live, /slice for C2. Read CLAUDE.md and docs/HANDOFF.md. Run /slice for slice C2: organisations. Goal: nonprofit and
> business pages, roles (owner, admin, coordinator, staff), admin approval, `/o/new/?kind=` (`orgs:new`),
> `/o/<org>/`, `/o/<org>/manage/` with manage views setting `request.org`, team and page editing, per
> docs/SITEMAP.md. Use C1's hooks: `accounts/services.py` `start_url` (owners start on their dashboard)
> and `after_join_url` (already links to `orgs:new`), `@services.exporter` for data export, and decide
> what deleting an account does to organisations the person owns.
> Done when: an approved organisation page is visible, and an owner who logs in lands on their dashboard.
> Out of scope: registry lookups (C3), volunteer days (C4).
