#!/usr/bin/env bash
# Creates what the restore drill needs in Google Cloud: its own service account, an empty secret for the drill database address and the Cloud Run job that restores the newest backup into it (slice SR2, docs/OPS.md, Restore drill).
# Usage: [SECRET_PREFIX=bv|bv-il] [PROJECT_ID=<id>] bash scripts/drill-setup.sh [--apply]
# Without --apply nothing is run: the commands are only printed (no gcloud call, no login needed). Safe to repeat.
# The job mounts ONLY the drill database address and the site's signing key, never the live database address: it cannot reach the live database. It also refuses any database not named for the drill (apps/core/drill.py).
# Order: 1) this script, 2) store-db-secret.sh drill (the address of the empty drill database), 3) this script again (it then deploys the job), 4) scheduler-setup.sh.
set -euo pipefail

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

DRY=1
case "${1:-}" in "") ;; --apply) DRY=0 ;; *) die "The only option is --apply" ;; esac

PROJECT_ID="${PROJECT_ID:-bettervolunteer-prod-4817}"
REGION="${REGION:-europe-west1}"
PREFIX="${SECRET_PREFIX:-bv}"
case "$PREFIX" in
  bv) SERVICE="bv-web"; BUCKET_DEFAULT="${PROJECT_ID}-bv-backups"; HOSTS_DEFAULT="bettervolunteer.org" ;;
  bv-il) SERVICE="bv-web-il"; BUCKET_DEFAULT="${PROJECT_ID}-bv-il-backups"; HOSTS_DEFAULT="il.bettervolunteer.org" ;;
  *) die "SECRET_PREFIX must be bv (United States) or bv-il (Israel)" ;;
esac
BUCKET="${BACKUP_BUCKET:-$BUCKET_DEFAULT}"
HOSTS="${DJANGO_ALLOWED_HOSTS:-$HOSTS_DEFAULT}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GCLOUD="$(command -v gcloud || echo "$HOME/google-cloud-sdk/bin/gcloud")"
JOB="${PREFIX}-restore-drill"
SA_NAME="${PREFIX}-drill"
SA="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
DRILL_SECRET="${PREFIX}-drill-database-url"
KEY_SECRET="${PREFIX}-django-secret-key"

# Prints the command (dry run) or runs it. Printed with %q so a line can be pasted into a shell.
g() { if [ "$DRY" = 1 ]; then printf '+ gcloud'; printf ' %q' "$@"; printf '\n'; else "$GCLOUD" "$@" </dev/null; fi; }
[ "$DRY" = 0 ] && { command -v "$GCLOUD" >/dev/null || die "gcloud is not on the PATH (try: export PATH=\"\$HOME/google-cloud-sdk/bin:\$PATH\")"; }
printf 'Project %s, region %s, job %s, %s\n' "$PROJECT_ID" "$REGION" "$JOB" "$([ "$DRY" = 1 ] && echo 'DRY RUN (nothing is changed; add --apply to run it)' || echo 'APPLYING')"

have() { [ "$DRY" = 0 ] && "$GCLOUD" "$@" </dev/null >/dev/null 2>&1; }

have iam service-accounts describe "$SA" --project "$PROJECT_ID" || \
  g iam service-accounts create "$SA_NAME" --project "$PROJECT_ID" --display-name "Restore drill (reads the newest backup, writes only to the drill database)"
have secrets describe "$DRILL_SECRET" --project "$PROJECT_ID" || \
  g secrets create "$DRILL_SECRET" --project "$PROJECT_ID" --replication-policy automatic
# Read access to the backup bucket and to the two secrets, nothing else.
g storage buckets add-iam-policy-binding "gs://${BUCKET}" --project "$PROJECT_ID" --member "serviceAccount:${SA}" --role roles/storage.objectViewer --quiet
for secret in "$DRILL_SECRET" "$KEY_SECRET"; do
  g secrets add-iam-policy-binding "$secret" --project "$PROJECT_ID" --member "serviceAccount:${SA}" --role roles/secretmanager.secretAccessor --quiet
done

# The job needs the drill address: it is deployed only once the secret holds a version.
if [ "$DRY" = 0 ] && [ -z "$("$GCLOUD" secrets versions list "$DRILL_SECRET" --project "$PROJECT_ID" --filter='state=enabled' --limit=1 --format='value(name)' </dev/null)" ]; then
  printf '\nThe secret %s has no address yet, so the job was not deployed.\nNext: make an empty database called bv_drill in the drill Neon project, copy its direct address, then run:\n  PROJECT_ID=%s SECRET_PREFIX=%s bash scripts/store-db-secret.sh drill\nand run this script again.\n' "$DRILL_SECRET" "$PROJECT_ID" "$PREFIX"
  exit 0
fi

# The same settings the instance's own backup job has (scripts/country_matrix.py): Israel adds its country and host.
DRILL_ENV="^@^DJANGO_ALLOWED_HOSTS=${HOSTS}@BV_BACKUP_BUCKET=${BUCKET}"
INSTANCE_ENV="$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import country_matrix as c; print(c.build({"IL_ENABLED": "1", "PROJECT_ID": sys.argv[2]})[1]["instance_env"])' "$HERE" "$PROJECT_ID")"
[ "$PREFIX" = bv-il ] && DRILL_ENV="${DRILL_ENV}@${INSTANCE_ENV}"

# The image that serves traffic now, not the newest revision (a deploy that has not moved traffic may hold an untested one).
if [ "$DRY" = 1 ]; then IMAGE="<the image that serves ${SERVICE} now, read by scripts/serving_image.py>"
else IMAGE="$(python3 -I "$HERE/serving_image.py" "$SERVICE" "$REGION" "$PROJECT_ID")"; fi
g run jobs deploy "$JOB" --region "$REGION" --project "$PROJECT_ID" --image "$IMAGE" \
  --service-account "$SA" \
  --command python --args "manage.py,restore_drill" \
  --set-secrets "DATABASE_URL=${DRILL_SECRET}:latest,DJANGO_SECRET_KEY=${KEY_SECRET}:latest" \
  --set-env-vars "$DRILL_ENV" \
  --memory 2Gi --task-timeout 1800s --max-retries 0
printf '\nNext: run it once by hand and read the line it prints (docs/OPS.md, Restore drill):\n  gcloud run jobs execute %s --region %s --project %s --wait\n' "$JOB" "$REGION" "$PROJECT_ID"
