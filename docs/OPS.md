# Operations: Cloud Run, Neon and deploys (slice A2)

## What runs where
| Part | Service | Name | Why |
|---|---|---|---|
| Site | Cloud Run, europe-west1 | `bv-web` (min 0, max 2 instances) | scales to zero, so no traffic costs nothing |
| Database | Neon Postgres (Free plan) | one project, region AWS Frankfurt `aws-eu-central-1` | closest listed Neon region to europe-west1 (Belgium); latency not yet measured |
| Images | Artifact Registry | `bv`, keeps the 3 newest | stays inside the free storage allowance |
| Profile pictures | Cloud Storage, europe-west1 | `bv-images-4817` (private) | members' photos and banners; billed from the first byte, see Image bucket below |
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
3. Build and push `bv-web:<commit>`; read which image `bv-web` serves now; back up the database with that image (job `bv-backup`, label `pre-migrate`; a failure stops the deploy here, before the database is touched); run the `bv-migrate` job with the new image (`migrate`, then `createcachetable`) and wait for it; deploy `bv-web`; run `scripts/smoke.py` against the live URL.
4. Manual run: Actions, deploy, Run workflow (from `main`). Stop all deploys: set `DEPLOY_ENABLED` to anything but `true`.

## Rollback and routine work
- Roll back the site: `gcloud run services update-traffic bv-web --region europe-west1 --to-revisions=<revision>=100` (revisions: `gcloud run revisions list --service bv-web --region europe-west1`). Migrations are not rolled back: write them so the old release still works (add first, remove later).
- Rotate a secret: add a version (`gcloud secrets versions add <name> --data-file=-`), then run the deploy workflow so new instances read it.
- Logs: Cloud Run, bv-web, Logs. The access log and warnings go to standard output.
- Smoke test any URL: `python3 scripts/smoke.py https://<host>` (add `--forwarded-https` for http://localhost).
- Delete everything: `gcloud projects delete <project id>` and delete the Neon project.

## Data safety (owner rule, 2026-10-29: nobody may ever lose anything they entered)
- Migrations only add. `scripts/check.py` (check `migrations`) fails any `RemoveField`, `DeleteModel`, `RenameField`, `RenameModel`, `AlterModelTable`, `AlterField`, `RunPython`, `RunSQL` or `SeparateDatabaseAndState` without a `# data-safe: <reason>` comment on its line or the line above.
- Before writing that comment: take a backup, run `restore_check` on it (see Backups below) and say so in the pull request. Neon Free keeps a 6-hour restore window and no scheduled backups (neon.com/docs/introduction/plans, read 2026-10-30; its backups page says one day, so confirm in the Neon console), so the backup in the bucket is the only independent copy.
- Remove in two releases: stop using the field in one, drop it in a later one. The old release must keep working while the new one rolls out (see Rollback).
- Never replace `DJANGO_SECRET_KEY`. Authenticator-app secrets are encrypted with a key made from it (`apps/accounts/crypto.py` reads `SECRET_KEY_FALLBACKS` too; settings now fill it from `DJANGO_SECRET_KEY_FALLBACKS`, but the deploy does not pass that variable), so a new value would make every stored authenticator secret unreadable and lock those members out. Wire the variable into the deploy before any rotation.

## Backups (what is copied, where, and how to restore)
- What: `manage.py backup_data` writes every table people write to (all but sessions, content types, permissions and the imported registers) as `bv-<label>-<time>.json.gz`, with a manifest of row counts and a SHA-256. It restores the file into a scratch SQLite database (`migrate`, `loaddata`, row counts compared) and uploads only if that proof passes; a failed proof uploads nothing and fails the job.
- When: before every migration in the deploy (job `bv-backup`, label `pre-migrate`; a failed backup stops the deploy before the database is touched) and nightly at 02:17 UTC (`.github/workflows/backup.yml`, label `daily`). The repository variable `BACKUP_BUCKET` switches both on; unset, the deploy skips the backup and shows a warning.
- Which code makes the copy: the image that is serving now, never the one being deployed. A release can add a table or a column, and until `migrate` runs the database does not have it, so `dumpdata` over the new models stops with `relation ... does not exist`. The G3 deploy of 2026-10-30 (run 41140590710, commit 726a06e, model `rewards.Pledge`) died this way and the failed copy correctly stopped it. The service only moves to a new image after `migrate` has succeeded, so the serving image knows exactly the tables that exist. The deploy reads it from the `bv-web` template (`spec.template.spec.containers[0].image`, which is also the newest revision after a rollback by traffic), points `bv-backup` at it, and refuses to go on if it is not a `bv-web` image from this project's registry. The nightly does the same before it runs. The dump never skips a missing table or column: that stops the backup and, before `migrate`, the deploy (PR 56's skip of tables not created yet was removed on the owner's decision, because it could not cover a column and let a dropped table pass the nightly). Consequences: a change to the backup code reaches the `pre-migrate` copy one release after it ships; a table a release adds is empty in its own `pre-migrate` copy (it does not exist yet) and is copied by the nightly once that release is serving; a copy made by an older release restores with a newer one, because migrations only add (`migrate`, then `loaddata`; shown in a local drill on 2026-10-31).
- By hand: `gh workflow run backup --repo SamuelLClemens/BetterVolunteer` (it points the job at the serving image first). Do not run `gcloud run jobs execute bv-backup` on its own: after a deploy the job still holds the previous release's image until the next nightly or deploy, which cannot read tables the new release added.
- Where: a private bucket made by `scripts/backup-setup.sh` (uniform access, public access prevention, seven-day soft delete, copies removed after 90 days). The site's service account may create objects there and nothing else. Copies hold personal data (emails, names): keep read access with the project owners. Authenticator secrets in a copy are encrypted with a key made from `DJANGO_SECRET_KEY`, so a restore needs the same secret.
- Set up once (owner): `bash scripts/backup-setup.sh`, then the two commands it prints (`gh variable set BACKUP_BUCKET`, `gh workflow run deploy`). The deploy creates the `bv-backup` job and takes the first copy.
- Restore: make an empty Neon database or branch, point `DATABASE_URL` at it, run `python manage.py migrate`, `python manage.py createcachetable` and `python manage.py loaddata <file>.json.gz`, then compare row counts with the manifest. Practise without risk: `python manage.py restore_check gs://<bucket>/<label>/<file>` (scratch SQLite, never the live database).
- Not in a copy: the imported nonprofit registers (`orgs.RegistryEntry`, about 1.25 million public rows nobody entered). With them the first run used more than 1 GiB and was killed (2026-10-30). After a restore, reload them: `PROJECT_ID=<id> bash scripts/load-registry.sh US`, then `IL`. Registry results saved for each organization (`RegistryClaim`) are in the copy.
- Limits: a dump is read into memory; move to `pg_dump` when a file passes about 200 MB. Uploaded files are not in the database: claim documents live in the claim bucket (next section).

## Claim documents bucket (retention settings)
- `gs://bv-claim-documents-4817`, europe-west1, private (public access prevention, uniform access). Built for legal item 18 in `docs/PLAN.md` (Omer Hanegbi or Omri Siri decide): a proof letter may carry a name and address and is meant to be gone when its claim is decided.
- Since 2026-10-30 (owner's decision): object versioning on, seven-day soft delete, and two lifecycle rules: delete any object 90 days after upload (the original rule) and delete any old version seven days after it stops being the current one. Before that, versioning was off and soft delete was 0, on purpose, so that a deleted letter was gone at once. The owner chose to turn both on so that a lost or overwritten file can be recovered, knowing this conflicts with item 18.
- Effect: when the site deletes or replaces a file, the old version is kept seven days, then seven more days in soft delete: about 14 days in all (lifecycle runs can lag by about a day). It is not gone at once, so item 18's "deleted when decided" is not met to the letter. The 90-day rule alone would have kept it for about 97 days, because its 90 days count from upload, not from deletion (Google: "the age of an object is unaffected by the object becoming a noncurrent version"). Erasing one sooner means deleting each version and the soft-deleted copy by hand.
- Second rule as stored (added 2026-10-30, owner's decision): `{"action":{"type":"Delete"},"condition":{"isLive":false,"daysSinceNoncurrentTime":7}}`. `--lifecycle-file` replaces the whole list, so any edit must keep both rules.
- Undo: `gcloud storage buckets update gs://bv-claim-documents-4817 --no-versioning --clear-soft-delete`. Versions and soft-deleted copies already kept stay until their own time runs out. To drop only the purge rule, upload a lifecycle file holding the 90-day rule alone.

## Image bucket (profile photos and banners, slices E1 and E1b)
- `gs://bv-images-4817`, europe-west1, private: uniform access, public access prevention enforced, seven-day soft delete, object versioning off, and no lifecycle rule on purpose (these are members' live pictures; an age-based delete would erase them). Only `bv-runtime` holds `roles/storage.objectUser` on it, on the bucket and not the project; Google's default project roles (owner, editor, viewer) also reach it, as they reach every bucket in the project. No key file exists: Cloud Run's service account supplies the credentials.
- Objects are `images/<32 hex>.jpg`, each a re-encoded JPEG of at most 2048 px. The site streams the bytes through its own address, so nothing ever points at the bucket. The nightly database backup holds no images: the bucket's soft delete (seven days) is the only copy of a removed one. Restoring a soft-deleted image takes the owner's own admin account and is done only to answer a legal request (legal item 36 in `docs/PLAN.md`).
- Switch: the repository variable `IMAGE_BUCKET` (the deploy passes it to the service as `BV_IMAGE_BUCKET`; `config/settings/prod.py` then adds `STORAGES["images"]`). Unset, every image page answers 404 and nothing can be stored. On: run the `deploy` workflow. Off (rollback): `gh variable delete IMAGE_BUCKET --repo SamuelLClemens/BetterVolunteer`, run the `deploy` workflow; stored files and rows stay and members see nothing. Set it by hand with `gcloud run services update` and the next deploy removes it, because the deploy replaces every variable.
- Cost: Cloud Storage in europe-west1 is billed from the first byte; the free allowance covers only some US regions, so confirm the price on Google's page before quoting it. Capacity plan in `docs/PLAN.md`: 10,000 members with two 300 KB images is about 6 GB, about US$0.15 a month.
- No virus scan: the site never opens an upload beyond re-encoding it, and serves only `image/jpeg`.

## Owner actions from the 2026-11-04 audit
1. DMARC (Cloudflare, no code): on `bettervolunteer.org` add a `TXT` record named `_dmarc` with the content `v=DMARC1; p=none; rua=mailto:<a monitored address>`, TTL Auto. The name had no record on 2026-11-04. `p=none` blocks nothing; it asks receivers for daily summaries, so use an address someone reads (a receiver may ignore an address on another domain unless that domain publishes `bettervolunteer.org._report._dmarc.<domain>` as a `TXT` with `v=DMARC1`, RFC 7489 section 7.1). Check: `dig +short TXT _dmarc.bettervolunteer.org`. Move to `p=quarantine`, then `p=reject`, once the summaries show the Resend mail passing.
2. Staff passwords (question): the admin now signs in through the site's own sign-in (`config/urls.py`), so the password `scripts/make-staff-login.sh` sets is never used there. Should staff accounts get an unusable password (`set_unusable_password()`), as members have? Recommended yes; the script would then stop making one. Until then the password is inert. Staff should also turn on a passkey or the authenticator app (`/en/settings/`): without one a staff account is protected by its mailbox alone.

## Client address behind Cloud Run (measured 2026-11-05)
- Measured (`uv run python scripts/client_counts.py`, numbers only, read-only): the newest 5,000 requests of `bv-web`, 2026-11-03 12:53 to 2026-11-04 23:59 UTC. The app's own access log (first field = `REMOTE_ADDR`) holds 1 distinct value on all 5,000 lines, in the link-local range: Cloud Run's front end, the same for every visitor. Cloud Run's request log (`httpRequest.remoteIp`, the real client) shows 337 distinct visitors in the same window (235 IPv4, 102 IPv6; the busiest 637 requests).
- Before this change every per-address limit was therefore ONE counter for the whole site: allauth's (sign-in codes 20 a minute, sign-ups 20, failed log-ins 10) and the waiting list's (20 tries in 10 minutes, a tripped honeypot counts 10). One script could have refused sign-in codes to everyone, and two honeypot hits closed the waiting list for 10 minutes.
- The fix is one number, `ALLAUTH_TRUSTED_PROXY_COUNT = 1` in `config/settings/prod.py`; `apps/waitlist/throttle.py` asks allauth for the address, so it governs both. allauth takes the entry that many places from the END of `X-Forwarded-For` (the front end's own, never one the visitor wrote), folds IPv6 to its /64 and falls back to `REMOTE_ADDR` when the header is absent. It is a code constant, not a variable: the deploy's `--set-env-vars` replaces the whole environment each time.
- Not measured: what `X-Forwarded-For` carries. Neither log records it, and Google documents only the load balancer's form (the visitor's address, then the balancer's own). That the direct Cloud Run path appends just the visitor's address is an inference, which the check below settles; the tests (`apps/accounts/tests/test_client_address.py`, `apps/waitlist/tests/test_client_address.py`) show what a wrong number does in each direction.
- Raise the number by one for each proxy put in front: a load balancer (planned before the public launch, see HANDOFF) or Cloudflare's orange cloud on the main name; change it in the same pull request as that move. Too high lets a visitor choose their own address; 0 is today's single counter. Too high a number with a short header makes allauth refuse the request.
- Check after the deploy (about 2 minutes, nothing is stored, no secret; never before the deploy: while the site still counts the proxy it would close the waiting list for everyone for 10 minutes). `python3 scripts/client_probe.py https://bettervolunteer.org --tries 25 --family 4` sends invalid waiting-list forms with a different `X-Forwarded-For` each time. A first refusal (429) at try 21 means the header you write is ignored; no refusal means the number is too high. While that machine is refused, `python3 scripts/client_probe.py https://bettervolunteer.org --tries 1 --family 6` (the other address family; or one try from a phone off Wi-Fi) must answer 200: a 429 means the whole site still shares one counter. The refusal ends after 10 minutes. If either check fails, set the number from that evidence in a new pull request.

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
