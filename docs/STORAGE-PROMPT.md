# Go-live prompt: private storage for claim documents (slice G1c)

Paste the block below into a new go-live session. It exists only until the storage is live: delete this file in the same pull request that records the result in docs/HANDOFF.md. Prepared 2026-10-27; the owner chose a private Cloud Storage bucket in europe-west1.

```text
Go-live: private storage for claim documents (slice G1c).

Read CLAUDE.md, docs/HANDOFF.md, docs/GO-LIVE.md and docs/OPS.md, then draft pull request 41
(https://github.com/SamuelLClemens/BetterVolunteer/pull/41) and the section "Documents for churches
and public agencies" of apps/orgs/README.md. Read no other application code; you do not change apps/.
The owner is new to this: one small step per message with reply buttons, plain words, the macOS
Terminal app, never ask them to paste a secret; check each step yourself with gcloud, gh and curl
(gcloud lives in ~/google-cloud-sdk/bin and is not on PATH). Branch ops/claim-storage from the latest
origin/main, never commit to main, stage named files only, no AI attribution lines.

DONE WHEN a synthetic document uploaded on https://bettervolunteer.org by a test church can be
downloaded by the staff login, is gone from the bucket the moment the claim is decided, and the
bucket is proven private.

WHAT THE APP ALREADY DOES
- The document step switches on when settings hold STORAGES["claim_documents"]. prod.py has none,
  so it is off: the pages answer 404, registration redirects as before, no dashboard card.
- It saves claims/<32 hex>.<pdf|jpg|png>, reads with storage.open(name, "rb") and deletes with
  storage.delete(name). It never asks for a public or signed URL. A failed delete is logged
  ("claim document file could not be deleted") and the decision still goes through.
- Measured 2026-10-27 (read only): project bettervolunteer-prod-4817 has the Storage API enabled, no
  bucket yet, and the service accounts bv-runtime (runs the site) and bv-deployer.

STEPS
1. Gate. `gh pr checks 41` must be green. PR 41 is safe to merge before the bucket: without the
   entry the step is off, and migration orgs/0003 only adds one table. Ask the owner with a button,
   then `gh pr ready 41`, `gh pr merge 41 --merge --delete-branch`, wait for the deploy run and
   `python3 scripts/smoke.py https://bettervolunteer.org` (expect 8/8).
2. Bucket (name bv-claim-documents-4817; names are global, so if it is taken add a suffix):
   gcloud storage buckets create gs://BUCKET --project=bettervolunteer-prod-4817 \
     --location=europe-west1 --default-storage-class=STANDARD \
     --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=0
   Soft delete is off on purpose: the 7-day default would keep a deleted letter for a week, against
   the "deleted when decided" rule (legal item 18). Check the flag spelling with `--help` first.
   Backstop: a lifecycle rule that deletes any object older than 90 days
   ({"rule":[{"action":{"type":"Delete"},"condition":{"age":90}}]} in a file outside the repository,
   then `gcloud storage buckets update gs://BUCKET --lifecycle-file=<file>`). It only catches a
   failed delete; a claim waiting longer than 90 days would lose its file, so tell the owner.
3. Access: `gcloud storage buckets add-iam-policy-binding gs://BUCKET
   --member="serviceAccount:bv-runtime@bettervolunteer-prod-4817.iam.gserviceaccount.com"
   --role=roles/storage.objectUser` on the bucket only, never the project. Nobody else: no allUsers,
   not bv-deployer, no person. Show the owner `get-iam-policy` afterwards. No key files anywhere:
   Cloud Run's service account supplies credentials by itself.
4. Code, one pull request: `uv add "django-storages[google]"` (keep the cryptography markers; commit
   pyproject.toml and uv.lock); in config/settings/prod.py, after STORAGES:
     if os.environ.get("BV_CLAIM_BUCKET"):
         STORAGES["claim_documents"] = {
             "BACKEND": "storages.backends.gcloud.GoogleCloudStorage",
             "OPTIONS": {"bucket_name": os.environ["BV_CLAIM_BUCKET"], "default_acl": None},
         }
   In deploy.yml add `CLAIM_BUCKET: ${{ vars.CLAIM_BUCKET }}` beside EMAIL_ENABLED and, in the
   service step, `[ -z "${CLAIM_BUCKET}" ] || ENVVARS="${ENVVARS}@BV_CLAIM_BUCKET=${CLAIM_BUCKET}"`.
   The deploy uses --set-env-vars, which replaces every variable, so one set by hand with gcloud
   would vanish at the next deploy. Run `uv run pytest`, `uv run python scripts/check.py`, ruff;
   wait for the guards run (it builds the image), then merge.
5. `gh variable set CLAIM_BUCKET --repo SamuelLClemens/BetterVolunteer --body BUCKET`, run the deploy
   workflow, wait for smoke 8/8. Without the variable the step stays off: that is also the rollback
   (clear the variable, redeploy).
6. Prove it on the live site with a synthetic file (a few bytes starting %PDF-, made outside the
   repository, never a real letter):
   a. If no staff login exists yet, do Open decisions 3 first (scripts/make-staff-login.sh).
   b. The owner registers "Test Chapel (delete me)" at /en/o/new/ (Another country, no number), lands
      on the proof page and adds the file. You check `gcloud storage ls -l gs://BUCKET/claims/`:
      one object of the right size.
   c. The owner signs in at /en/admin/, opens the organization, uses Download on the document.
      Signed out and as a non-staff person, /en/proof/<id>/ must answer 404 (curl).
   d. The owner sets Status to Not approved and saves. You check the bucket is empty and the
      admin row reads "Deleted <date>". Then the owner deletes the test organization.
   e. Privacy: `gcloud storage buckets describe gs://BUCKET` shows uniform access on, public access
      prevention enforced, europe-west1, and the versioning and soft delete settings that docs/OPS.md
      records under "Claim documents bucket (retention settings)": versioning on and seven-day soft
      delete since 2026-10-30, the owner's choice, so do not expect soft delete 0; an anonymous
      `curl -s -o /dev/null -w "%{http_code}" https://storage.googleapis.com/BUCKET/claims/x.pdf`
      is 401 or 403, never 200.
7. Record it in a docs-only pull request: the go-live section of docs/HANDOFF.md (bucket, region,
   who has access, lifecycle, how to turn it off), a row in docs/OPS.md (Cloud Storage is billed in
   europe-west1; its free allowance covers only some US regions, so confirm the price on Google's page
   before quoting it; expected use is a few megabytes for a short time, under the US$1 budget alert),
   and delete docs/STORAGE-PROMPT.md. The build track's "Next" line in HANDOFF is the build
   session's to clean up.

TELL THE OWNER at the end: legal item 18 (docs/PLAN.md) is still open for Omer Hanegbi or Omri Siri
(holding such letters at all, retention, bucket region), and the documents have no virus scan.
Never print or commit a key, token or connection string.
```
