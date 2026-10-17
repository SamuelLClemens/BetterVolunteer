# Handoff — 2026-10-17

## Shipped
- A2 live — [PR #6](https://github.com/SamuelLClemens/BetterVolunteer/pull/6), [PR #7](https://github.com/SamuelLClemens/BetterVolunteer/pull/7) (main b24be7d): Cloud Run `bv-web` at https://bv-web-rxerhqbh6a-ew.a.run.app (project `bettervolunteer-prod-4817`, number 536378759014, europe-west1, revision bv-web-00004-hvm), Neon in Frankfurt, 3 secrets in Secret Manager, GitHub variables set, `DEPLOY_ENABLED=true`: every merge to `main` deploys.
- B4 prep — [PR #5](https://github.com/SamuelLClemens/BetterVolunteer/pull/5): `docs/GO-LIVE.md` (8 phases for a first-timer), bettervolunteer.org is the main address (.com redirects), `CUSTOM_HOSTS` feeds `DJANGO_ALLOWED_HOSTS`, DNS moves to Cloudflare (registrar stays Namecheap).
- First-run fixes (#6, #7): bootstrap sets the quota project only after the project exists; registry create retried; Python base image from `mirror.gcr.io` (ECR Public 429 on GitHub runners); `scripts/store-db-secret.sh` stores a Neon address from the clipboard without printing it; health check moved to `/health` (Cloud Run's front end answers `/healthz` itself).
- C1 accounts — PR #4, unchanged (see `apps/accounts/README.md`).

## Verified
- Deploy run 39049189126: success. `scripts/smoke.py` on the live URL 8/8 (health ok, en 200, he right to left, CSP, Permissions-Policy, X-Frame-Options, HSTS, hashed CSS).
- Bootstrap first real run complete: project, billing, APIs, registry, service accounts, secrets (1 version each), IAM, GitHub OIDC, placeholder, US$1 budget. Pooled and direct Neon hosts belong to the same endpoint.
- Each PR: `check.py` green, ruff clean, pytest exit 0 (120 tests); CI guards and image green on #6 and #7.
- Not run: `shot.py` layout check (375 and 1280 px) against the live URL.

## Not done / known issues
- No production email: sign-in codes cannot be sent (GO-LIVE phase 7: Resend account, then a `bv-email-password` secret and `DJANGO_EMAIL_*` in `deploy.yml`).
- bettervolunteer.org not connected (phases 4-6). The .org DNS still fails (old FastComet nameservers); .com is untouched (Namecheap email forwarding and a Canva page).
- Domain mapping is a Google Preview, "not production-ready": put a load balancer in front before the public launch.
- Passkeys belong to the host: create none on the run.app address.
- A Neon password was pasted in chat on 2026-10-16; that project was deleted. The live addresses were stored only through the helper.
- Carried from C1: ru, fr, pt-br and de lose the brand name beside "Join" on phones; admin-made users need a second code; German du/Sie (T2); rate limits per instance.

## Open decisions (need the user)
1. Does anyone use an @bettervolunteer.org address? — recommended: confirm "no" before the nameserver change (phase 4.0).
2. Legal (Omer Hanegbi or Omri Siri): is a self-confirmed 18+ box enough; export and deletion retention.
3. Shared rate-limit cache for production — recommended: a database cache table.

## Next session prompt
> Read CLAUDE.md, docs/HANDOFF.md and docs/GO-LIVE.md. Continue go-live at phase 4 (move bettervolunteer.org to Cloudflare; the owner has an account), then phase 5 (Cloud Run domain mapping, `CUSTOM_HOSTS`, redeploy). The owner is new to this: one small step per message, plain chat replies, the macOS Terminal app (the in-app panel and links do not work for them), never ask them to paste a secret.
> Done when: `python3 scripts/smoke.py https://bettervolunteer.org` passes 8/8 and the browser shows the padlock. Out of scope: the .com redirect (6.2), Resend email (phase 7), slice C2.
