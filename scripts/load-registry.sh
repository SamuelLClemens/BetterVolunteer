#!/usr/bin/env bash
# Loads (or refreshes) a country's official nonprofit register into the live database as a one-off Cloud Run job from the live image, then deletes the job. It needs no new secret: the job reuses the two the website already has.
# Run it yourself in the Terminal. Usage: PROJECT_ID=<id> bash scripts/load-registry.sh US   (or IL; add --dry-run to count only, --source=<list> for one list)
# A country loads every list it has, in order (US: pub78 then bmf; IL: amutot then endowments); --source=pub78|bmf|amutot|endowments loads just one.
# The first US load reads about 1.25 million rows (Publication 78) and then about 1.98 million records of the EO BMF, and takes several minutes; later runs only write what changed. Run it monthly (see apps/orgs/README.md).
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v gcloud >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"
: "${PROJECT_ID:?Set PROJECT_ID, for example bettervolunteer-prod-4817}"
COUNTRY="${1:-}"
case "$COUNTRY" in US|IL) ;; *) die "Say which country to load: US or IL (usage: PROJECT_ID=<id> bash scripts/load-registry.sh US)" ;; esac
EXTRA=""
for option in "${@:2}"; do
  case "$option" in
    --dry-run|--source=pub78|--source=bmf|--source=amutot|--source=endowments|--source=nces_schools|--source=imls_libraries|--source=il_authorities|--source=il_schools) EXTRA="${EXTRA},${option}" ;;
    *) die "The only extra options are --dry-run and --source=pub78, bmf, amutot, endowments, nces_schools, imls_libraries, il_authorities or il_schools (the last four load only once data/registry_lists.json switches them on)" ;;
  esac
done

REGION=europe-west1
SERVICE=bv-web
JOB="bv-load-registry-$(printf '%s' "$COUNTRY" | tr 'A-Z' 'a-z')"
RUNTIME_EMAIL="bv-runtime@${PROJECT_ID}.iam.gserviceaccount.com"

IMAGE="$(gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" --format='value(spec.template.spec.containers[0].image)')"
[ -n "$IMAGE" ] || die "Could not read the live image"
STORED="DATABASE_URL=bv-database-url-direct:latest,DJANGO_SECRET_KEY=bv-django-secret-key:latest"  # the two Secret Manager entries the website already uses
ARGS="manage.py,load_registry,${COUNTRY}"
ARGS="${ARGS}${EXTRA}"

printf '\nCreating a temporary job to load the %s register from the live image...\n' "$COUNTRY"
gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
gcloud run jobs create "$JOB" --region="$REGION" --project="$PROJECT_ID" --image="$IMAGE" \
  --service-account="$RUNTIME_EMAIL" --command=python --args="$ARGS" \
  --set-secrets="$STORED" \
  --set-env-vars="DJANGO_ALLOWED_HOSTS=bettervolunteer.org" \
  --memory=1Gi --cpu=1 --max-retries=0 --task-timeout=3600s >/dev/null

printf 'Running it (the first US load takes several minutes; this window waits)...\n'
STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESULT=0
gcloud run jobs execute "$JOB" --region="$REGION" --project="$PROJECT_ID" --wait >/dev/null 2>&1 || RESULT=1

sleep 5
printf '\nWhat the job reported:\n'
gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=${JOB} AND timestamp>=\"${STARTED}\"" \
  --project="$PROJECT_ID" --limit=30 --order=asc --format='value(textPayload)' 2>/dev/null \
  | grep -E 'Loading|Done|Would change|Size|Error|error|CommandError' || printf '(no lines yet: open Cloud Run > Jobs > %s > Logs in the Cloud Console)\n' "$JOB"

gcloud run jobs delete "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1 || true
if [ "$RESULT" = 0 ]; then
  printf '\nDone: the %s register is loaded. The temporary job was deleted.\n' "$COUNTRY"
else
  printf '\nThe load failed (see the lines above). The temporary job was deleted; nothing half-finished needs cleaning, run it again.\n'
  exit 1
fi
