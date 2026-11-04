# Go-live prompt: private storage for profile photos and banners (slice E1)

Paste the block below into a new go-live session. It exists only until the storage is live: delete this file in the same pull request that records the result in docs/HANDOFF.md. Prepared 2026-11-04 from `docs/STORAGE-PROMPT.md`; the owner's plan chose a private Cloud Storage bucket in europe-west1 (docs/PLAN.md, E1 row and legal item 24).

```text
Go-live: private storage for profile images (slice E1).

Read CLAUDE.md, docs/HANDOFF.md, docs/GO-LIVE.md and docs/OPS.md, then the E1 pull request (the number is in
docs/HANDOFF.md) and apps/media/README.md. Read no other application code; you do not change apps/ except
config/settings/prod.py and, only if the build session has not, the workflow. The owner is new to this: one
small step per message with reply buttons, plain words, the macOS Terminal app, never ask them to paste a
secret; check each step yourself with gcloud, gh and curl (gcloud lives in ~/google-cloud-sdk/bin and is not on
PATH). Branch ops/image-storage from the latest origin/main, never commit to main, stage named files only.

DONE WHEN the bucket exists and is proven private, only Cloud Run's service account can use it, and the
service starts with images switched on. (No page uploads an image until slice E1b, so the first real
upload is proved after E1b ships; see step 7.)

WHAT THE APP ALREADY DOES
- Images switch on when settings hold STORAGES["images"]. prod.py has none, so they are off: the route
  /images/<key>/ answers 404 for everyone and nothing can be stored. E1 is safe to merge before the bucket.
- It writes with storage.save("images/<32 lowercase hex>.jpg", ContentFile(bytes)), reads with
  storage.open(name, "rb") and deletes with storage.delete(name). That is the whole object key layout: one
  folder, "images/", then a random 128-bit name and ".jpg". No user id, no upload name, no other folder.
  Every object is a JPEG of at most 2048 px (usually 100 to 800 KB; never above 10 MB).
- It never asks for a public URL or a signed URL (a test forbids it): the bytes are streamed through our own
  domain, so the bucket needs no public access, no signing permission and no key file.
- Removing an image, or deleting an account, deletes the object. A failed delete is logged ("image file <key>
  could not be deleted"), the member's action still succeeds, and apps.media.services.finish_removals()
  retries it (a scheduled job can call it later; none is needed to go live).
- Measured 2026-10-27 (docs/STORAGE-PROMPT.md, read only): project bettervolunteer-prod-4817 has the Storage
  API enabled and the service accounts bv-runtime (runs the site) and bv-deployer. Re-check before use.

STEPS
1. Gate. The E1 pull request must be merged and its deploy green (smoke 8/8). Without the setting the step
   is off, so merging first is safe.
2. Bucket (name bv-images-4817; names are global, so if it is taken add a suffix):
   gcloud storage buckets create gs://BUCKET --project=bettervolunteer-prod-4817 \
     --location=europe-west1 --default-storage-class=STANDARD \
     --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=7d
   Soft delete stays at 7 days on purpose: legal item 24 and the E1 row say a removed image is deleted after
   a 7-day soft delete, and that copy is the only one (the nightly backup holds no images). Check the flag
   spelling with `--help` first. Object versioning stays off. NO lifecycle rule that deletes objects: these
   are live profile photos, and an age-based delete (as the claim bucket has as a backstop) would erase
   members' pictures. Confirm with `gcloud storage buckets describe` that no lifecycle rule is set.
3. Access: `gcloud storage buckets add-iam-policy-binding gs://BUCKET
   --member="serviceAccount:bv-runtime@bettervolunteer-prod-4817.iam.gserviceaccount.com"
   --role=roles/storage.objectUser` on the bucket only, never the project. Nobody else: no allUsers, not
   bv-deployer, no person. Show the owner `get-iam-policy` afterwards. No key files anywhere: Cloud Run's
   service account supplies credentials by itself. Restoring a soft-deleted image needs the owner's own
   admin account and is only done to answer a legal request (legal item 36).
4. Code, one pull request. django-storages[google] is already a dependency (G1c). In config/settings/prod.py,
   after the claim documents entry:
     if os.environ.get("BV_IMAGE_BUCKET"):
         STORAGES["images"] = {
             "BACKEND": "storages.backends.gcloud.GoogleCloudStorage",
             "OPTIONS": {"bucket_name": os.environ["BV_IMAGE_BUCKET"], "default_acl": None},
         }
   In deploy.yml add `IMAGE_BUCKET: ${{ vars.IMAGE_BUCKET }}` beside CLAIM_BUCKET and, in the service step,
   `[ -z "${IMAGE_BUCKET}" ] || ENVVARS="${ENVVARS}@BV_IMAGE_BUCKET=${IMAGE_BUCKET}"`. The deploy uses
   --set-env-vars, which replaces every variable, so one set by hand with gcloud would vanish at the next
   deploy. Run `uv run pytest`, `uv run python scripts/check.py`, ruff; wait for the guards run (it builds the
   image), then merge. The strict CSP is unchanged: img-src stays 'self' and data:.
5. `gh variable set IMAGE_BUCKET --repo SamuelLClemens/BetterVolunteer --body BUCKET`, run the deploy
   workflow, wait for smoke 8/8. Without the variable images stay off: that is also the rollback (clear the
   variable, redeploy); rows and files stay where they are and members see nothing.
6. Prove it is private and reachable by the right account only:
   a. `gcloud storage buckets describe gs://BUCKET` shows uniform access on, public access prevention
      enforced, soft delete 7 days, europe-west1, no lifecycle rule.
   b. An anonymous `curl -s -o /dev/null -w "%{http_code}" https://storage.googleapis.com/BUCKET/images/x.jpg`
      is 401 or 403, never 200. `curl -s -o /dev/null -w "%{http_code}" https://bettervolunteer.org/images/
      00000000000000000000000000000000/` is 404 (same as for any refused request).
   c. Write test as the runtime account, with no member data: copy scripts/load-registry.sh's pattern (a
      temporary Cloud Run job from the live image, same service account and variables, no new secret) and run
      `python -c` that does django.setup(), then apps.media.store.save(key, bytes) with a few generated bytes
      and a random key from store.new_key(), store.open_file(key).read() to compare, store.delete(key), and
      prints only OK or FAILED. Check `gcloud storage ls gs://BUCKET/images/` is empty afterwards and delete
      the job. Never use a real photo.
7. After slice E1b ships (it adds the upload page and, after E3a, the public photo): the owner uploads a
   synthetic picture on https://bettervolunteer.org, you check one object of a few hundred KB appears under
   images/, the picture shows only to its owner while the profile is private, then Remove deletes the object
   (it stays recoverable for 7 days). Record the result in HANDOFF.
8. Record it in a docs-only pull request: the go-live section of docs/HANDOFF.md (bucket, region, who has
   access, soft delete, how to turn it off), a row in docs/OPS.md (Cloud Storage is billed in europe-west1;
   its free allowance covers only some US regions, so confirm the price on Google's page before quoting it;
   docs/PLAN.md capacity plan: 10,000 members with two 300 KB images is about 6 GB, about US$0.15 a month),
   and delete docs/IMAGES-PROMPT.md, then run `uv run python scripts/map.py` (the map lists docs).

TELL THE OWNER at the end: legal items 24 and 36 (docs/PLAN.md) are still open for Omer Hanegbi or Omri Siri
(retention, the 7-day soft delete, what a photo of another person needs, the wording shown to members), and
the images have no virus scan (the app re-encodes every file and serves only image/jpeg).
Never print or commit a key, token or connection string.
```
