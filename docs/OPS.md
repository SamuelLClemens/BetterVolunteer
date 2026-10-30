# Operations: Cloud Run, Neon and deploys (slice A2)

## What runs where
| Part | Service | Name | Why |
|---|---|---|---|
| Site | Cloud Run, europe-west1 | `bv-web` (min 0, max 2 instances) | scales to zero, so no traffic costs nothing |
| Database | Neon Postgres (Free plan) | one project, region AWS Frankfurt `aws-eu-central-1` | closest listed Neon region to europe-west1 (Belgium); latency not yet measured |
| Images | Artifact Registry | `bv`, keeps the 3 newest | stays inside the free storage allowance |
| Secrets | Secret Manager | `bv-django-secret-key`, `bv-database-url` (pooled), `bv-database-url-direct` | the site never receives a key in the image or in GitHub |
| Migrations | Cloud Run job | `bv-migrate` | uses the direct (unpooled) Neon string |
| Deploys | GitHub Actions `deploy.yml` | OIDC, no stored keys | only this repository on `main` may deploy |

Identities: `bv-runtime` runs the site and reads only the three secrets. `bv-deployer` can deploy Cloud Run, push to the one registry and act as `bv-runtime`; nothing else.

## Part 1: accounts (the owner; about 15 minutes)
1. Google Cloud: sign in at console.cloud.google.com, accept the terms, create a billing account with a card. Usage inside the free tier stays at US$0.
2. Neon: sign up at neon.com, create one project in AWS Europe (Frankfurt). Open Connect and keep the page open: you need the pooled and the direct connection strings in part 2. Never paste them into a chat, a file or an issue.
3. Sign the Google CLI in (opens a browser). It was installed at `~/google-cloud-sdk`:
   `export PATH="$HOME/google-cloud-sdk/bin:$PATH"` then `gcloud auth login`

## Part 2: one-time setup (the owner runs it; safe to repeat)
```bash
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
PROJECT_ID=bettervolunteer-prod-<4 random digits> bash scripts/gcp-bootstrap.sh
```
The script creates the project and links billing, enables the APIs, creates the registry, the two service accounts, the secrets (it asks for the two Neon strings with hidden input), the GitHub trust and a placeholder public service, and a US$1 budget alert. It ends by printing three `gh variable set` commands. Run them; the last one, `DEPLOY_ENABLED`, switches deploys on. Budget alerts email the billing admins; they do not stop spending.

## How a deploy works
1. A pull request is merged to `main`; the `guards` workflow passes (it builds and smoke tests the image too).
2. `deploy.yml` starts only if `DEPLOY_ENABLED` is `true`. GitHub proves its identity to Google (OIDC); Google issues credentials that expire within the hour.
3. Build and push `bv-web:<commit>`; run the `bv-migrate` job and wait for it; deploy `bv-web`; run `scripts/smoke.py` against the live URL.
4. Manual run: Actions, deploy, Run workflow (from `main`). Stop all deploys: set `DEPLOY_ENABLED` to anything but `true`.

## Rollback and routine work
- Roll back the site: `gcloud run services update-traffic bv-web --region europe-west1 --to-revisions=<revision>=100` (revisions: `gcloud run revisions list --service bv-web --region europe-west1`). Migrations are not rolled back: write them so the old release still works (add first, remove later).
- Rotate a secret: add a version (`gcloud secrets versions add <name> --data-file=-`), then run the deploy workflow so new instances read it.
- Logs: Cloud Run, bv-web, Logs. The access log and warnings go to standard output.
- Smoke test any URL: `python3 scripts/smoke.py https://<host>` (add `--forwarded-https` for http://localhost).
- Delete everything: `gcloud projects delete <project id>` and delete the Neon project.

## Data safety (owner rule, 2026-10-29: nobody may ever lose anything they entered)
- Migrations only add. `scripts/check.py` (check `migrations`) fails any `RemoveField`, `DeleteModel`, `RenameField`, `RenameModel`, `AlterModelTable`, `AlterField`, `RunPython`, `RunSQL` or `SeparateDatabaseAndState` without a `# data-safe: <reason>` comment on its line or the line above.
- Before writing that comment: keep a copy you can restore, prove the restore on a scratch database, and say so in the pull request. Neon Free keeps a 6-hour restore window and no scheduled backups (neon.com/docs/introduction/plans, read 2026-10-30; its backups page says one day, so confirm in the Neon console), so make a manual snapshot or a `pg_dump` first.
- Remove in two releases: stop using the field in one, drop it in a later one. The old release must keep working while the new one rolls out (see Rollback).
- Never replace `DJANGO_SECRET_KEY`. Authenticator-app secrets are encrypted with a key made from it (`apps/accounts/crypto.py` reads `SECRET_KEY_FALLBACKS` too, but production settings and the deploy do not set that list), so a new value would make every stored authenticator secret unreadable and lock those members out. Wire the fallbacks before any rotation.

## Limits and costs (read 2026-10-12)
| Item | Free allowance | Our use |
|---|---|---|
| Cloud Run requests (per billing account, per month) | 2 million requests, 180,000 vCPU-seconds, 360,000 GiB-seconds | unknown until measured; whether europe-west1 qualifies is not confirmed, so the budget alert is the guard |
| Secret Manager | first 6 active secret versions, then US$0.06 per version per month | 3 versions |
| Artifact Registry | first 0.5 GiB per month, then about US$0.10 per GiB-month; same-location transfer is free | 3 images, size not yet measured |
| Neon Free | 100 CU-hours per project per month, 1 GB storage per project, compute suspends after 5 minutes idle (cannot be turned off) | first request after idle wakes the database; wake time not yet measured |

Sources: Google Cloud free tier, Cloud Run, Secret Manager and Artifact Registry pricing pages (as summarised by search on 2026-10-12; the pricing tables did not render, so confirm before quoting to a client); Neon plans page (neon.com/docs/introduction/plans) and regions page (neon.com/docs/introduction/regions).

## Notes and traps
- No HTTP startup probe on Cloud Run: it sends the instance address as the Host header and Django answers 400. The default TCP probe is used. `/health` is for external monitors and `smoke.py`.
- Never use `/healthz` on Cloud Run: Google's front end answers it with its own 404 before the request reaches the container (measured 2026-10-16 on the run.app address; `/readyz` and other paths ending in z reach the app). The first deploy's smoke test failed on it.
- `DJANGO_ALLOWED_HOSTS` is set by the workflow from the service URL; custom domains are added by the repository variable `CUSTOM_HOSTS` (slice B4; steps in `docs/GO-LIVE.md`). `CSRF_TRUSTED_ORIGINS` follows `ALLOWED_HOSTS` automatically.
- Production refuses to start without `DJANGO_SECRET_KEY` and `DATABASE_URL`, so it can never fall back to a throwaway SQLite file.
- The crowd hero ships in the image from `apps/pages/static/pages/img/` (owner's decision 2026-10-19; licence unconfirmed, see docs/PLAN.md legal item 9). `local-assets/` stays excluded.
- Cost control is by design, not a switch: scale to zero, max 2 instances, 3 images kept, secrets limited to 3 versions.
