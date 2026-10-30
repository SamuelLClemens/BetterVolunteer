#!/usr/bin/env bash
# One-time setup for database backups: a private bucket the site's service account may add files to but never read or delete (docs/OPS.md, Backups). Safe to repeat.
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
REGION="${REGION:-europe-west1}"
BUCKET="${BACKUP_BUCKET:-${PROJECT_ID}-bv-backups}"
RUNTIME_SA="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"
GCLOUD="$(command -v gcloud || echo "$HOME/google-cloud-sdk/bin/gcloud")"

echo "Project ${PROJECT_ID}, bucket gs://${BUCKET} in ${REGION}"

if "$GCLOUD" storage buckets describe "gs://${BUCKET}" --project "$PROJECT_ID" >/dev/null 2>&1; then
  echo "Bucket exists; leaving its data alone."
else
  # Uniform access and public access prevention: no object can ever be made public.
  "$GCLOUD" storage buckets create "gs://${BUCKET}" --project "$PROJECT_ID" --location "$REGION" \
    --uniform-bucket-level-access --public-access-prevention
fi

# Soft delete keeps a mistakenly deleted copy recoverable for seven days.
"$GCLOUD" storage buckets update "gs://${BUCKET}" --project "$PROJECT_ID" --soft-delete-duration=7d

# Copies older than 90 days are removed; the nightly and pre-migration copies are small.
LIFECYCLE="$(mktemp)"
trap 'rm -f "$LIFECYCLE"' EXIT
echo '{"rule":[{"action":{"type":"Delete"},"condition":{"age":90}}]}' > "$LIFECYCLE"
"$GCLOUD" storage buckets update "gs://${BUCKET}" --project "$PROJECT_ID" --lifecycle-file "$LIFECYCLE"

# Create-only: the job can add a file but not read, replace or delete one.
"$GCLOUD" storage buckets add-iam-policy-binding "gs://${BUCKET}" --project "$PROJECT_ID" \
  --member "serviceAccount:${RUNTIME_SA}" --role roles/storage.objectCreator >/dev/null

cat <<EOF

Done. Last step: tell the deploy about the bucket, then run a deploy so the backup job is created.
  gh variable set BACKUP_BUCKET --body ${BUCKET} --repo SamuelLClemens/BetterVolunteer
  gh workflow run deploy --repo SamuelLClemens/BetterVolunteer
EOF
