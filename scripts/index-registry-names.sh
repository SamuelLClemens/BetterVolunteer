#!/usr/bin/env bash
# Times the register name search on the live database, builds a trigram index on the register names, times it again and keeps the index only if it halves the median time (slice L7). A one-off Cloud Run job from the live image, deleted afterwards; it needs no new secret.
# Run it yourself in the Terminal, after the owner has agreed to it. Usage: PROJECT_ID=<id> bash scripts/index-registry-names.sh   (add --measure-only to time the search and build nothing, --drop to remove the index again)
# Read-only until the index is built; building it adds an index of an estimated 100 MB or less (the command measures it and stops without room under the 700 MB limit). The numbers it prints go into the pull request of slice L7 and apps/orgs/NOTES.md.
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-4817}"
EXTRA=""
for option in "$@"; do
  case "$option" in
    --measure-only|--drop) EXTRA="${EXTRA},${option}" ;;
    *) die "The only options are --measure-only and --drop" ;;
  esac
done

REGION=europe-west1
SERVICE=bv-web
JOB="bv-index-names"
RUNTIME_EMAIL="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"

IMAGE="$(gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.template.spec.containers[0].image)')"
[ -n "$IMAGE" ] || die "Could not read the live image"
STORED="DATABASE_URL=bv-database-url-direct:latest,DJANGO_SECRET_KEY=bv-django-secret-key:latest"  # the two Secret Manager entries the website already uses
ARGS="manage.py,index_registry_names${EXTRA}"

printf '\nCreating a temporary job to time the name search from the live image...\n'
gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
gcloud run jobs create "$JOB" --region="$REGION" --project="$PROJECT_ID" --image="$IMAGE" \
  --service-account="$RUNTIME_EMAIL" --command=python --args="$ARGS" \
  --set-secrets="$STORED" \
  --set-env-vars="DJANGO_ALLOWED_HOSTS=bettervolunteer.org" \
  --memory=1Gi --cpu=1 --max-retries=0 --task-timeout=1800s >/dev/null

printf 'Running it (a few minutes; this window waits)...\n'
STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESULT=0
gcloud run jobs execute "$JOB" --region="$REGION" --project="$PROJECT_ID" --wait >/dev/null 2>&1 || RESULT=1

sleep 5
printf '\nWhat the job reported:\n'
gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=${JOB} AND timestamp>=\"${STARTED}\"" \
  --project="$PROJECT_ID" --limit=40 --order=asc --format='value(textPayload)' 2>/dev/null \
  | grep -E 'Size|index|Without|With|ms|Kept|Removed|Error|error|CommandError' || printf '(no lines yet: open Cloud Run > Jobs > %s > Logs in the Cloud Console)\n' "$JOB"

gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
if [ "$RESULT" = 0 ]; then
  printf '\nDone. The temporary job was deleted.\n'
else
  printf '\nThe job failed (see the lines above). The temporary job was deleted; nothing half-finished needs cleaning.\n'
  exit 1
fi
