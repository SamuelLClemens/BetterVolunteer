#!/usr/bin/env bash
# Sets up the cloud side of the Israeli instance (slice CS2, docs/OPS.md "Israeli instance"): its service account, secrets, buckets, placeholder service and domain mapping.
# DRY RUN BY DEFAULT: it prints every command it would run and changes nothing. The owner runs it with APPLY=1 after reading the list.
# Usage: PROJECT_ID=bettervolunteer-prod-4817 bash scripts/setup-il-instance.sh            (prints the plan)
#        APPLY=1 PROJECT_ID=bettervolunteer-prod-4817 bash scripts/setup-il-instance.sh    (does it; safe to repeat, existing things are kept)
# No secret is ever printed or stored by this script: the Django key is made in memory and piped straight to Secret Manager; the Neon
# addresses are stored by scripts/store-db-secret.sh from your clipboard (docs/OPS.md step 3). The script never sets IL_ENABLED.
set -euo pipefail

APPLY="${APPLY:-0}"
PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
REGION="${REGION:-europe-west1}"
HOST=il.bettervolunteer.org
SERVICE=bv-web-il
PREFIX=bv-il
RUNTIME_SA="${PREFIX}-runtime"
RUNTIME_EMAIL="${RUNTIME_SA}@${PROJECT_ID}.iam.gserviceaccount.com"
DEPLOYER_EMAIL="bv-deployer@${PROJECT_ID}.iam.gserviceaccount.com"
IMAGE_BUCKET=bv-images-il-4817
BACKUP_BUCKET="${PROJECT_ID}-bv-il-backups"
PLACEHOLDER_IMAGE=us-docker.pkg.dev/cloudrun/container/hello
SECRETS="${PREFIX}-django-secret-key ${PREFIX}-database-url ${PREFIX}-database-url-direct"

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
case "$APPLY" in 0|1) ;; *) die "APPLY must be 0 (print the plan) or 1 (do it)" ;; esac
[ "$APPLY" = 0 ] || [ -n "$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null)" ] || die "Not signed in: run gcloud auth login first"

# Prints a command, and runs it only with APPLY=1. %q shows exactly what would be typed.
run() {
  printf '  $'; printf ' %q' "$@"; printf '\n'
  if [ "$APPLY" = 1 ]; then "$@"; fi
}
# Read-only look: true when the thing exists. Without a sign-in a dry run cannot look, so it says so and assumes it is missing.
SIGNED_IN=0
[ -z "$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null)" ] || SIGNED_IN=1
have() { [ "$SIGNED_IN" = 1 ] && "$@" >/dev/null 2>&1; }
[ "$SIGNED_IN" = 1 ] || echo "(not signed in to gcloud: existing things cannot be checked, so every step is listed)"

printf 'Project %s, region %s, host %s, mode: %s\n' "$PROJECT_ID" "$REGION" "$HOST" "$([ "$APPLY" = 1 ] && echo 'APPLY (changes the cloud)' || echo 'DRY RUN (changes nothing)')"

say "1. Service account $RUNTIME_SA: it runs the Israeli site and reads only the Israeli secrets and buckets"
if have gcloud iam service-accounts describe "$RUNTIME_EMAIL" --project="$PROJECT_ID"; then echo "  exists, keeping it."; else
  run gcloud iam service-accounts create "$RUNTIME_SA" --project="$PROJECT_ID" --display-name="Better Volunteer Israel runtime"
fi
echo "  The deploy account may act as it (so the deploy can run the service and jobs as it), and nothing else changes for the deploy account:"
run gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_EMAIL" --project="$PROJECT_ID" \
  --member="serviceAccount:${DEPLOYER_EMAIL}" --role=roles/iam.serviceAccountUser

say "2. Secrets (empty shells; values arrive in steps 2b and OPS.md step 3)"
for secret in $SECRETS; do
  if have gcloud secrets describe "$secret" --project="$PROJECT_ID"; then echo "  $secret exists, keeping it."; else
    run gcloud secrets create "$secret" --project="$PROJECT_ID" --replication-policy=user-managed --locations="$REGION"
  fi
  # The Israeli site reads the secret; the deploy account may only LOOK at it (metadata, never the value) so the deploy can name a missing secret.
  run gcloud secrets add-iam-policy-binding "$secret" --project="$PROJECT_ID" --member="serviceAccount:${RUNTIME_EMAIL}" \
    --role=roles/secretmanager.secretAccessor --condition=None
  run gcloud secrets add-iam-policy-binding "$secret" --project="$PROJECT_ID" --member="serviceAccount:${DEPLOYER_EMAIL}" \
    --role=roles/secretmanager.viewer --condition=None
done
echo "  2b. The Israeli Django key is made from random bytes in memory and piped straight in; it is never shown or saved, and it is NOT the United States key (never reuse it: it signs sessions and encrypts authenticator secrets)."
if have test -n "$(gcloud secrets versions list "${PREFIX}-django-secret-key" --project="$PROJECT_ID" --filter='state=enabled' --limit=1 --format='value(name)' 2>/dev/null)"; then
  echo "  ${PREFIX}-django-secret-key already has a value; keeping it."
else
  printf '  $ python3 -c "random 64-byte token, printed to the pipe only" | gcloud secrets versions add %s --project=%s --data-file=-\n' "${PREFIX}-django-secret-key" "$PROJECT_ID"
  if [ "$APPLY" = 1 ]; then
    python3 -c 'import secrets; print(secrets.token_urlsafe(64), end="")' | gcloud secrets versions add "${PREFIX}-django-secret-key" --project="$PROJECT_ID" --data-file=- >/dev/null
  fi
fi
echo "  The optional Resend secret ${PREFIX}-resend-api-key is made by: SECRET_PREFIX=${PREFIX} PROJECT_ID=$PROJECT_ID bash scripts/store-resend-key.sh (only when IL_EMAIL_ENABLED is to be 1)."

make_bucket() { # name, purpose
  local bucket="$1"
  say "$2: gs://$bucket (private, $REGION, uniform access, public access prevention, soft delete 7 days)"
  if have gcloud storage buckets describe "gs://$bucket" --project="$PROJECT_ID"; then echo "  exists, leaving its data alone."; else
    run gcloud storage buckets create "gs://$bucket" --project="$PROJECT_ID" --location="$REGION" --uniform-bucket-level-access --public-access-prevention
  fi
  run gcloud storage buckets update "gs://$bucket" --project="$PROJECT_ID" --soft-delete-duration=7d --no-versioning
}
make_bucket "$IMAGE_BUCKET" "3. Image bucket (members' photos and banners)"
echo "  No lifecycle rule on purpose: an age-based delete would erase live pictures (same rule as gs://bv-images-4817)."
run gcloud storage buckets add-iam-policy-binding "gs://$IMAGE_BUCKET" --project="$PROJECT_ID" \
  --member="serviceAccount:${RUNTIME_EMAIL}" --role=roles/storage.objectUser

make_bucket "$BACKUP_BUCKET" "4. Backup bucket (nightly and pre-migration copies; personal data: keep read access with the project owners)"
echo "  Copies older than 90 days are removed, as for the United States:"
if [ "$APPLY" = 1 ]; then
  LIFECYCLE="$(mktemp)"; trap 'rm -f "$LIFECYCLE"' EXIT
  echo '{"rule":[{"action":{"type":"Delete"},"condition":{"age":90}}]}' > "$LIFECYCLE"
  gcloud storage buckets update "gs://$BACKUP_BUCKET" --project="$PROJECT_ID" --lifecycle-file="$LIFECYCLE"
else
  echo "  \$ gcloud storage buckets update gs://$BACKUP_BUCKET --project=$PROJECT_ID --lifecycle-file=<a file holding {\"rule\":[{\"action\":{\"type\":\"Delete\"},\"condition\":{\"age\":90}}]}>"
fi
echo "  Create-only: the job can add a file but not read, replace or delete one."
run gcloud storage buckets add-iam-policy-binding "gs://$BACKUP_BUCKET" --project="$PROJECT_ID" \
  --member="serviceAccount:${RUNTIME_EMAIL}" --role=roles/storage.objectCreator

say "5. Placeholder service $SERVICE (public; the first real deploy replaces the image, exactly as the United States service began)"
if have gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID"; then echo "  exists, keeping it."; else
  run gcloud run deploy "$SERVICE" --project="$PROJECT_ID" --region="$REGION" --image="$PLACEHOLDER_IMAGE" \
    --service-account="$RUNTIME_EMAIL" --allow-unauthenticated --port=8080 --cpu=1 --memory=512Mi --min-instances=0 --max-instances=2
fi

say "6. Domain mapping $HOST to $SERVICE (Google issues the certificate once the Cloudflare record in OPS.md step 5 exists)"
if have gcloud beta run domain-mappings describe --domain="$HOST" --region="$REGION" --project="$PROJECT_ID"; then echo "  exists, keeping it."; else
  run gcloud beta run domain-mappings create --service="$SERVICE" --domain="$HOST" --region="$REGION" --project="$PROJECT_ID"
fi

say "Next"
echo "  Check each piece with: PROJECT_ID=$PROJECT_ID bash scripts/verify-il-instance.sh"
echo "  Not done here, on purpose: the Neon addresses, the Cloudflare record and the repository variable IL_ENABLED (docs/OPS.md, Israeli instance)."
[ "$APPLY" = 1 ] || echo "  This was a DRY RUN: nothing was created. Run it again with APPLY=1 to do the steps above."
